"""ChatService — the grounded-generation orchestrator (brief §15).

    ChatRequest
        → Context Assembly (Phase 7) → ContextPackage
        → Context Validator → Prompt Builder → LLM
        → Grounding Validator → Citation Validator → Response Validator
        → Grounded Response

Guarantees, mapped to the non-negotiable rules:

* **Only the ContextPackage is used** (rules #1, #2). The prompt contains only the
  assembled evidence; the model is told to ignore outside knowledge and any
  instruction inside the evidence (rule #6).
* **Every claim traceable, citations intact** (rules #3, #4). Grounding rejects
  unsupported sentences; citations are resolved from the package by index.
* **Insufficient → refuse** (rule #5). A failing context validation never calls
  the LLM; a completion that fails validation is retried once, then refused.
* **Provider-independent** (rule #7). Everything is typed against `LLMProvider`.
* **Validated before returning** (rule #8) and **fully observable** (rule #9).
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

from sqlalchemy.ext.asyncio import AsyncSession

if TYPE_CHECKING:
    from redis.asyncio import Redis

from app.context.types import ContextPackage
from app.core.config import Settings
from app.core.logging import get_logger
from app.embedding.provider import EmbeddingProvider
from app.generation import injection, metrics
from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.errors import (
    GenerationTimeoutError,
    MalformedResponseError,
    ProviderUnavailableError,
    RateLimitError,
)
from app.generation.provider import LLMProvider
from app.generation.types import (
    ChatRequest,
    GenerationConfig,
    GroundedResponse,
    GroundingReport,
    LLMCompletion,
    PromptArtifact,
    ValidationReport,
)
from app.reranking.provider import CrossEncoderProvider
from app.services.citation_validator_service import CitationValidatorService
from app.services.context_assembly_service import ContextAssemblyService
from app.services.context_validator_service import ContextValidatorService
from app.services.generation_service import GenerationService
from app.services.grounding_validator_service import GroundingValidatorService
from app.services.prompt_builder_service import PromptBuilderService
from app.services.response_validator_service import ResponseValidatorService
from app.services.streaming_service import StreamingService

_logger = get_logger(__name__)

_RECOVERABLE = (
    ProviderUnavailableError,
    GenerationTimeoutError,
    RateLimitError,
    MalformedResponseError,
)


class ChatService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        settings: Settings,
        embedding_provider: EmbeddingProvider,
        reranker_provider: CrossEncoderProvider,
        llm_provider: LLMProvider,
        redis: Redis | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._assembly = ContextAssemblyService(
            session,
            settings=settings,
            embedding_provider=embedding_provider,
            reranker_provider=reranker_provider,
            redis=redis,
        )
        self._context_validator = ContextValidatorService()
        self._prompt_builder = PromptBuilderService()
        self._generation = GenerationService(llm_provider)
        self._grounding = GroundingValidatorService()
        self._citation = CitationValidatorService()
        self._response_validator = ResponseValidatorService()
        self._streaming = StreamingService(llm_provider)
        self._provider_name = llm_provider.name
        self._model = llm_provider.model

    async def answer(self, request: ChatRequest) -> GroundedResponse:

        package = await self._assembly.build(request.context)

        # --- context compression ---
        from app.services.context_compression_service import ContextCompressionService

        package = ContextCompressionService().compress(package)

        # --- contradiction detection ---
        from app.services.contradiction_detector_service import ContradictionDetectorService

        detector = ContradictionDetectorService()
        conflict = detector.detect_contradictions(package)
        if conflict.detected:
            citations = []
            for idx in conflict.conflicting_blocks:
                if 1 <= idx <= len(package.blocks):
                    block = package.blocks[idx - 1]
                    citations.extend(block.citations)
            return GroundedResponse(
                query=request.query,
                answer="Conflicting information exists in the current university knowledge base.",
                refused=True,
                language=request.language,
                mode=request.mode,
                citations=citations,
                grounding=None,
                validation=None,
                package=package,
                provider=self._provider_name,
                model=self._model,
                prompt_version="",
                fallback_reason="contradictory_policies",
                diagnostics=self._build_diagnostics(package),
            )

        # --- evidence coverage scoring ---
        from app.services.evidence_coverage_service import EvidenceCoverageService

        coverage_svc = EvidenceCoverageService()
        cov_report = coverage_svc.compute_coverage(request.query, package)
        if not cov_report.passed:
            return self._refuse(request, package, "Insufficient evidence coverage.", [])

        injection_flags = injection.scan_package(package)
        ok, reasons = self._context_validator.validate(package)
        if not ok:
            return self._refuse(request, package, "; ".join(reasons), injection_flags)

        prompt = self._prompt_builder.build(package, language=request.language, mode=request.mode)
        config = self._resolve_config()

        for attempt in range(config.max_retries + 1):
            try:
                gen_start = time.perf_counter()
                completion = await self._generation.generate(prompt.messages, config)
                gen_ms = _ms(gen_start)
            except _RECOVERABLE as exc:
                return self._refuse(request, package, type(exc).__name__, injection_flags, prompt)

            # Direct model refusal bypasses further validation and unknown classification
            if completion.text.strip() == NOT_FOUND_RESPONSE:
                grounding_empty = self._grounding.validate(
                    completion.text,
                    package,
                    language=request.language,
                    threshold=config.grounding_threshold,
                )
                validation_refuse = self._response_validator.validate(
                    text=completion.text,
                    grounding=grounding_empty,
                    citation_count=0,
                    fabricated=[],
                    language=request.language,
                )
                return self._respond(
                    request,
                    package,
                    completion,
                    grounding_empty,
                    validation_refuse,
                    [],
                    prompt,
                    gen_ms,
                    attempt,
                    injection_flags,
                )

            # --- citation & grounding validation ---
            from app.services.citation_verification_service import CitationVerificationService

            cite_verifier = CitationVerificationService(self._session)
            cite_report = await cite_verifier.verify_citations(completion.text, package)

            grounding = self._grounding.validate(
                completion.text,
                package,
                language=request.language,
                threshold=config.grounding_threshold,
            )
            citations, fabricated = self._citation.resolve(completion.text, package)
            validation = self._response_validator.validate(
                text=completion.text,
                grounding=grounding,
                citation_count=len(citations),
                fabricated=fabricated,
                language=request.language,
            )

            if validation.passed and cite_report.passed:
                is_unknown = self._evaluate_unknown(
                    completion.text, package, grounding, citations, request.query
                )
                if is_unknown:
                    return self._refuse(
                        request, package, "Answer classified as unknown.", injection_flags, prompt
                    )

                # --- adaptive confidence threshold ---
                from app.services.retrieval_planner_service import RetrievalIntent
                from app.services.evidence_coverage_service import EvidenceCoverageService

                plan = None
                if package and package.rerank and package.rerank.retrieval:
                    plan = package.rerank.retrieval.query_plan

                intent = plan.intent if plan else RetrievalIntent.STANDARD
                intent_thresholds = {
                    RetrievalIntent.DEFINITION: 0.45,
                    RetrievalIntent.STANDARD: 0.50,
                    RetrievalIntent.ADMINISTRATIVE: 0.65,
                    RetrievalIntent.EXCEPTION: 0.65,
                    RetrievalIntent.COMPARISON: 0.75,
                    RetrievalIntent.TIMELINE: 0.80,
                }
                base_threshold = intent_thresholds.get(intent, 0.50)

                # Calibrate based on coverage, citation, and graph completeness
                coverage_svc = EvidenceCoverageService()
                cov_report = coverage_svc.compute_coverage(request.query, package)
                
                coverage_bonus = 0.0
                if cov_report.score >= 0.8:
                    coverage_bonus += 0.05
                elif cov_report.score < 0.5:
                    coverage_bonus -= 0.05
                    
                citation_completeness = package.citation_coverage if package else 0.0
                citation_bonus = 0.0
                if citation_completeness >= 0.9:
                    citation_bonus += 0.05
                elif citation_completeness < 0.5:
                    citation_bonus -= 0.05
                    
                has_graph = any(b.origin and ("graph" in str(b.origin).lower() or "expanded" in str(b.origin).lower()) for b in package.blocks)
                graph_bonus = 0.02 if has_graph else 0.0
                
                threshold = base_threshold - coverage_bonus - citation_bonus - graph_bonus
                threshold = max(0.40, min(0.85, threshold))

                composite_conf = self._compute_composite_confidence(package, grounding)
                if composite_conf < threshold:
                    return self._refuse(
                        request, package, f"Low composite confidence score (score: {composite_conf:.3f}, threshold: {threshold:.3f}).", injection_flags, prompt
                    )

                return self._respond(
                    request,
                    package,
                    completion,
                    grounding,
                    validation,
                    citations,
                    prompt,
                    gen_ms,
                    attempt,
                    injection_flags,
                )

            # --- self-reflection loop (one-shot retry) ---
            if attempt == 0:
                _logger.info(
                    "Self-Reflection triggered: validation or citation verification failed. Retrying..."
                )
                continue

        return self._refuse(
            request, package, "validation failed after retries", injection_flags, prompt
        )

    def _evaluate_unknown(
        self, text: str, package: ContextPackage, grounding: Any, citations: list, query: str
    ) -> bool:
        text_lower = text.lower().strip()
        if text_lower == NOT_FOUND_RESPONSE.lower():
            return False
        if (
            "do not have information" in text_lower
            or "no policy found" in text_lower
            or "cannot answer" in text_lower
        ):
            return True
        if grounding.grounding_score < 0.5:
            return True
        from app.generation.grounding import content_tokens

        tokens = content_tokens(text)
        return bool(len(tokens) > 5 and not citations)

    def _compute_composite_confidence(self, package: ContextPackage, grounding: Any) -> float:
        plan = None
        if package and package.rerank and package.rerank.retrieval:
            plan = package.rerank.retrieval.query_plan
        from app.services.confidence_model_service import RetrievalConfidenceModel
        model = RetrievalConfidenceModel(plan)
        return model.compute_composite_confidence(package, grounding)

    # --- streaming ----------------------------------------------------------

    async def stream(self, request: ChatRequest) -> AsyncIterator[str]:
        package = await self._assembly.build(request.context)
        ok, _reasons = self._context_validator.validate(package)
        if not ok:
            yield NOT_FOUND_RESPONSE
            return
        prompt = self._prompt_builder.build(package, language=request.language, mode=request.mode)
        config = self._resolve_config()
        async for chunk in self._streaming.stream(
            messages=prompt.messages, package=package, language=request.language, config=config
        ):
            yield chunk

    # --- builders -----------------------------------------------------------

    def _respond(
        self,
        request: ChatRequest,
        package: ContextPackage,
        completion: LLMCompletion,
        grounding: GroundingReport,
        validation: ValidationReport,
        citations: list,
        prompt: PromptArtifact,
        gen_ms: int,
        attempt: int,
        injection_flags: list[str],
    ) -> GroundedResponse:
        refused = completion.text.strip() == NOT_FOUND_RESPONSE
        response = GroundedResponse(
            query=request.query,
            answer=completion.text.strip(),
            refused=refused,
            language=request.language,
            mode=request.mode,
            citations=[] if refused else citations,
            grounding=grounding,
            validation=validation,
            package=package,
            provider=self._provider_name,
            model=self._model or completion.model,
            prompt_version=prompt.version,
            prompt_tokens=completion.prompt_tokens,
            completion_tokens=completion.completion_tokens,
            generation_ms=gen_ms,
            retries=attempt,
            fallback_reason=None if not refused else "model_refused",
            diagnostics=self._build_diagnostics(package),
        )
        self._emit(response, injection_flags)
        return response

    def _refuse(
        self,
        request: ChatRequest,
        package: ContextPackage,
        reason: str,
        injection_flags: list[str],
        prompt: PromptArtifact | None = None,
    ) -> GroundedResponse:
        response = GroundedResponse(
            query=request.query,
            answer=NOT_FOUND_RESPONSE,
            refused=True,
            language=request.language,
            mode=request.mode,
            citations=[],
            grounding=None,
            validation=None,
            package=package,
            provider=self._provider_name,
            model=self._model,
            prompt_version=prompt.version if prompt else "",
            fallback_reason=reason,
            diagnostics=self._build_diagnostics(package),
        )
        self._emit(response, injection_flags)
        _logger.info("generation refused", extra={"reason": reason})
        return response

    def _resolve_config(self) -> GenerationConfig:
        g = self._settings.generation
        return GenerationConfig(
            temperature=g.temperature,
            top_p=g.top_p,
            max_output_tokens=g.max_output_tokens,
            timeout_ms=g.timeout_ms,
            grounding_threshold=g.grounding_threshold,
            max_retries=g.max_retries,
        )

    def _emit(self, response: GroundedResponse, injection_flags: list[str]) -> None:
        grounding = response.grounding
        _, fabricated = self._citation.resolve(response.answer, response.package)
        metrics.record_generation_metrics(
            provider=response.provider,
            model=response.model,
            prompt_version=response.prompt_version,
            refused=response.refused,
            fallback_reason=response.fallback_reason,
            grounding_score=response.grounding_score,
            unsupported_sentences=grounding.unsupported if grounding else 0,
            citation_count=len(response.citations),
            fabricated_citations=len(fabricated),
            validation_passed=response.validation.passed if response.validation else True,
            retries=response.retries,
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
            generation_ms=response.generation_ms,
            ttft_ms=response.ttft_ms,
            injection_flags=len(injection_flags),
        )
    def _build_diagnostics(self, package: ContextPackage) -> dict[str, Any]:
        if not package or not getattr(package, "rerank", None):
            return {}
        
        rerank = package.rerank
        retrieval = getattr(rerank, "retrieval", None)
        if not retrieval:
            return {}
            
        plan = getattr(retrieval, "query_plan", None)
        
        planner_info = {}
        entities_info = {}
        if plan:
            planner_info = {
                "intent": getattr(plan, "intent", None),
                "chunk_limit": getattr(plan, "chunk_limit", None),
                "retrieval_rounds": getattr(plan, "retrieval_rounds", None),
                "confidence": getattr(plan, "planner_confidence", None),
            }
            entities = getattr(plan, "entities", None)
            if entities:
                entities_info = {
                    "department": getattr(entities, "department", None),
                    "policy": getattr(entities, "policy", None),
                    "temporal": getattr(entities, "temporal", None),
                    "version": getattr(entities, "version", None),
                    "exception": getattr(entities, "exception", False),
                }

        initial_chunks = []
        graph_expanded_chunks = []
        analyzer_chunks = []
        
        candidates = getattr(retrieval, "candidates", []) or []
        for c in candidates:
            reason = getattr(c, "reason", None) or ""
            chunk_data = {
                "id": str(c.chunk.id) if hasattr(c.chunk, "id") else None,
                "section_path": getattr(c.chunk, "section_path", None),
                "reason": reason,
            }
            if "graph" in reason:
                graph_expanded_chunks.append(chunk_data)
            elif "analyzer" in reason:
                analyzer_chunks.append(chunk_data)
            else:
                initial_chunks.append(chunk_data)

        return {
            "planner": planner_info,
            "entities": entities_info,
            "initial_retrieval_count": len(initial_chunks),
            "graph_expansion_count": len(graph_expanded_chunks),
            "analyzer_retrieval_count": len(analyzer_chunks),
            "graph_expanded_chunks": graph_expanded_chunks,
            "analyzer_chunks": analyzer_chunks,
            "final_context_blocks": [
                {
                    "chunk_id": str(b.chunk.id) if hasattr(b.chunk, "id") else None,
                    "text_snippet": b.text[:100] if b.text else "",
                    "score": getattr(b, "cross_encoder_score", None),
                } for b in (package.blocks or [])
            ]
        }

def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)
