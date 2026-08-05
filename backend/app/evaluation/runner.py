"""Evaluation runner — executes the pipeline over golden cases (brief §1, §22).

Runs each case at the requested scope, collecting the artifacts the aggregator
needs. Designed for scale (brief §22): each case gets its **own** DB session (a
single `AsyncSession` is not concurrency-safe), execution is bounded by a
semaphore, and the run is **resumable** (skip already-done case ids). Because each
case is stateless and self-contained, the same design distributes across workers
without architectural change (ADR-011 D5).
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable, Sequence

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.context.evaluation import ContextEvaluationReport, evaluate_context
from app.context.types import ContextRequest
from app.core.config import Settings
from app.core.logging import get_logger
from app.embedding.provider import EmbeddingProvider
from app.evaluation.types import CaseResult, EvaluationScope, GoldenCase
from app.generation.provider import LLMProvider
from app.generation.types import ChatRequest, Language
from app.reranking.provider import CrossEncoderProvider
from app.reranking.types import RerankRequest
from app.retrieval.types import RetrievalRequest
from app.services.chat_service import ChatService
from app.services.context_assembly_service import ContextAssemblyService
from app.services.hybrid_reranking_service import HybridRerankingService
from app.services.hybrid_retrieval_service import HybridRetrievalService

_logger = get_logger(__name__)

_LANGUAGE = {
    "en": Language.EN,
    "hi": Language.HI,
    "hinglish": Language.HINGLISH,
    "roman_hindi": Language.HINGLISH,
}


class EvaluationRunner:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        settings: Settings,
        embedding_provider: EmbeddingProvider,
        reranker_provider: CrossEncoderProvider,
        llm_provider: LLMProvider | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._embedding = embedding_provider
        self._reranker = reranker_provider
        self._llm = llm_provider

    async def run(
        self,
        cases: Sequence[GoldenCase],
        *,
        institution_id: uuid.UUID,
        scope: EvaluationScope,
        concurrency: int | None = None,
        done_ids: set[str] | None = None,
        on_result: Callable[[CaseResult], Awaitable[None]] | None = None,
    ) -> list[CaseResult]:
        done = done_ids or set()
        pending = [c for c in cases if c.id not in done]
        sem = asyncio.Semaphore(concurrency or self._settings.evaluation.concurrency)

        async def _run_one(case: GoldenCase) -> CaseResult:
            async with sem:
                result = await self._evaluate_case(case, institution_id, scope)
                if on_result is not None:
                    await on_result(result)
                return result

        return list(await asyncio.gather(*[_run_one(c) for c in pending]))

    async def _evaluate_case(
        self, case: GoldenCase, institution_id: uuid.UUID, scope: EvaluationScope
    ) -> CaseResult:
        started = time.perf_counter()
        try:
            async with self._session_factory() as session:
                return await self._dispatch(session, case, institution_id, scope)
        except Exception as exc:  # noqa: BLE001 - one bad case must not fail the run
            _logger.warning("evaluation case failed", extra={"case_id": case.id}, exc_info=True)
            return CaseResult(
                case_id=case.id,
                should_answer=case.should_answer,
                ranked_chunk_ids=[],
                baseline_chunk_ids=[],
                relevant_chunk_ids=list(case.relevant_chunk_ids),
                forbidden_chunk_ids=list(case.forbidden_chunk_ids),
                governance_ok=True,
                explainable=False,
                latencies={"pipeline": int((time.perf_counter() - started) * 1000)},
                error=type(exc).__name__,
            )

    async def _dispatch(
        self,
        session: AsyncSession,
        case: GoldenCase,
        institution_id: uuid.UUID,
        scope: EvaluationScope,
    ) -> CaseResult:
        req = RetrievalRequest(query=case.query, institution_id=institution_id)
        if scope is EvaluationScope.RETRIEVAL:
            return await self._retrieval_case(session, case, req)
        if scope is EvaluationScope.RERANKING:
            return await self._rerank_case(session, case, req)
        if scope is EvaluationScope.CONTEXT:
            return await self._context_case(session, case, req)
        return await self._generation_case(session, case, req)

    # --- per-scope handlers -------------------------------------------------

    async def _retrieval_case(
        self, session: AsyncSession, case: GoldenCase, req: RetrievalRequest
    ) -> CaseResult:
        service = HybridRetrievalService(session, settings=self._settings, provider=self._embedding)
        result = await service.retrieve(req)
        ranked = [str(c.chunk.id) for c in result.candidates]
        return self._case(
            case,
            ranked,
            ranked,
            explainable=all(c.governance is not None for c in result.candidates),
            pipeline_ms=result.total_duration_ms,
        )

    async def _rerank_case(
        self, session: AsyncSession, case: GoldenCase, req: RetrievalRequest
    ) -> CaseResult:
        service = HybridRerankingService(
            session,
            settings=self._settings,
            embedding_provider=self._embedding,
            reranker_provider=self._reranker,
        )
        result = await service.rerank(RerankRequest(retrieval=req))
        ranked = [str(c.chunk.id) for c in result.candidates]
        baseline = [str(c.chunk.id) for c in result.retrieval.candidates]
        return self._case(
            case,
            ranked,
            baseline,
            explainable=all(c.reason for c in result.candidates) if result.candidates else True,
            pipeline_ms=result.timings.total_ms + result.retrieval.total_duration_ms,
        )

    async def _context_case(
        self, session: AsyncSession, case: GoldenCase, req: RetrievalRequest
    ) -> CaseResult:
        service = ContextAssemblyService(
            session,
            settings=self._settings,
            embedding_provider=self._embedding,
            reranker_provider=self._reranker,
        )
        package = await service.build(ContextRequest(rerank=RerankRequest(retrieval=req)))
        ranked = [str(b.chunk_id) for b in package.blocks]
        baseline = [str(c.chunk.id) for c in package.rerank.retrieval.candidates]
        ctx = evaluate_context(package, retrieved_ids=set(baseline))
        return self._case(
            case,
            ranked,
            baseline,
            explainable=bool(package.trace) or not package.blocks,
            pipeline_ms=package.timings.total_ms,
            context_metrics=_ctx_floats(ctx),
        )

    async def _generation_case(
        self, session: AsyncSession, case: GoldenCase, req: RetrievalRequest
    ) -> CaseResult:
        if self._llm is None:
            raise RuntimeError("generation scope requires an LLM provider")
        service = ChatService(
            session,
            settings=self._settings,
            embedding_provider=self._embedding,
            reranker_provider=self._reranker,
            llm_provider=self._llm,
        )
        response = await service.answer(
            ChatRequest(
                context=ContextRequest(rerank=RerankRequest(retrieval=req)),
                language=_LANGUAGE.get(case.language, Language.EN),
            )
        )
        package = response.package
        ranked = [str(b.chunk_id) for b in package.blocks]
        baseline = [str(c.chunk.id) for c in package.rerank.retrieval.candidates]
        ctx = evaluate_context(package, retrieved_ids=set(baseline))
        grounding = response.grounding
        gen_metrics = {
            "grounding_score": response.grounding_score,
            "hallucinated": 1.0 if (grounding and grounding.unsupported > 0) else 0.0,
            "citation_ok": (
                1.0
                if (
                    not response.refused
                    and response.citations
                    and (response.validation is None or response.validation.no_fabricated_citations)
                )
                else 0.0
            ),
        }
        return self._case(
            case,
            ranked,
            baseline,
            explainable=response.grounding is not None or response.refused,
            pipeline_ms=package.timings.total_ms + response.generation_ms,
            context_metrics=_ctx_floats(ctx),
            generation_metrics=gen_metrics,
            refused=response.refused,
        )

    # --- shared -------------------------------------------------------------

    def _case(
        self,
        case: GoldenCase,
        ranked: list[str],
        baseline: list[str],
        *,
        explainable: bool,
        pipeline_ms: int,
        context_metrics: dict[str, float] | None = None,
        generation_metrics: dict[str, float] | None = None,
        refused: bool = False,
    ) -> CaseResult:
        forbidden = set(case.forbidden_chunk_ids)
        governance_ok = not (forbidden & set(ranked))
        return CaseResult(
            case_id=case.id,
            should_answer=case.should_answer,
            ranked_chunk_ids=ranked,
            baseline_chunk_ids=baseline,
            relevant_chunk_ids=list(case.relevant_chunk_ids),
            forbidden_chunk_ids=list(case.forbidden_chunk_ids),
            governance_ok=governance_ok,
            explainable=explainable,
            latencies={"pipeline": pipeline_ms},
            context_metrics=context_metrics,
            generation_metrics=generation_metrics,
            refused=refused,
        )


def _ctx_floats(report: ContextEvaluationReport) -> dict[str, float]:
    return {k: float(v) for k, v in report.as_dict().items() if isinstance(v, int | float | bool)}
