"""QuizOrchestratorService — the first complete learning workflow.

Student request → retrieval → context → prompt → generation → parse → grounding +
citation + MCQ + explanation + duplicate validation → artifact → registry →
evaluation → observability → response.

It orchestrates existing components and owns no business logic that belongs
elsewhere: retrieval/context (reused via an injectable retriever), generation
(reused), the Quiz Engine core (Increment 1), and the Learning Artifact Registry
(Increment 2). No unsupported question can reach the client; when nothing survives
validation, it returns a deterministic refusal — never a degraded quiz.
"""

from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.context.types import Citation
from app.core.config import Settings
from app.generation.types import GenerationConfig, Language, LLMCompletion, LLMMessage
from app.learning.orchestrator_metrics import record_quiz_orchestration_metrics
from app.learning.quiz_builder import assemble_artifact, build_quiz_question
from app.learning.quiz_evidence import EvidenceRetriever, QuizEvidence
from app.learning.quiz_parser import ParsedQuestion, parse_quiz_questions
from app.learning.quiz_payload import quiz_to_payload
from app.learning.quiz_prompt import PROMPT_VERSION, build_quiz_prompt
from app.learning.quiz_validation import DEFAULT_THRESHOLD, validate_question
from app.learning.registry_cache import InMemoryArtifactCache
from app.learning.registry_service import LearningArtifactRegistry, RegisterInput, RegisterResult
from app.learning.registry_types import ArtifactType, compute_cache_key
from app.learning.types import Difficulty, QuestionType, QuizArtifact, QuizQuestion, QuizRequest
from app.models.learning import LearningArtifact

GENERATOR_VERSION = "quiz-orchestrator-v1"
EVALUATION_VERSION = "quiz-eval-v1"


class Generator(Protocol):
    async def generate(
        self, messages: list[LLMMessage], config: GenerationConfig
    ) -> LLMCompletion: ...


@dataclass(frozen=True, slots=True)
class QuizGenerationRequest:
    institution_id: uuid.UUID
    topic: str
    count: int = 5
    difficulty: Difficulty = Difficulty.MEDIUM
    question_types: tuple[QuestionType, ...] = (QuestionType.MULTIPLE_CHOICE,)
    language: Language = Language.EN
    department: str | None = None
    course: str | None = None
    subject: str | None = None
    unit: str | None = None
    concept: str | None = None

    def to_core_request(self) -> QuizRequest:
        return QuizRequest(
            institution_id=str(self.institution_id),
            topic=self.topic,
            count=self.count,
            difficulty=self.difficulty,
            question_types=self.question_types,
            language=self.language,
        )

    @property
    def logical_key(self) -> str:
        return f"quiz:{self.institution_id}:{self.topic.lower().strip()}:{self.difficulty.value}"


@dataclass(frozen=True, slots=True)
class QuizGenerationResult:
    quiz: QuizArtifact | None  # None on a cache hit (not regenerated)
    artifact: LearningArtifact | None  # None when refused (nothing persisted)
    deduplicated: bool
    evaluation_id: str | None


@dataclass(slots=True)
class _ValidationTally:
    questions: list[QuizQuestion] = field(default_factory=list)
    rejected: int = 0
    grounding_failures: int = 0
    citation_failures: int = 0
    duplicate_failures: int = 0


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


class QuizOrchestratorService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        settings: Settings,
        retriever: EvidenceRetriever,
        generator: Generator,
        provider_name: str,
        model: str,
        cache: InMemoryArtifactCache | None = None,
    ) -> None:
        self._settings = settings
        self._retriever = retriever
        self._generator = generator
        self._provider_name = provider_name
        self._model = model
        self._cache = cache
        self._registry = LearningArtifactRegistry(session, cache=cache)

    async def generate_quiz(self, request: QuizGenerationRequest) -> QuizGenerationResult:
        t0 = time.perf_counter()
        core = request.to_core_request()

        # 1. retrieval + context assembly (reused; never bypassed)
        t = time.perf_counter()
        evidence = await self._retriever.retrieve(
            topic=request.topic,
            institution_id=request.institution_id,
            department=request.department,
            language=None,
        )
        retrieval_ms = _ms(t)

        if not evidence.sufficient or not evidence.block_texts:
            return self._refuse(request, core, "refused_no_evidence", retrieval_ms, t0)

        corpus_version = self._corpus_version(evidence)

        # cache hit → an identical request against the same corpus is already
        # persisted; skip generation entirely (the cache can't serve stale — its
        # key embeds the corpus/prompt/evaluation versions).
        cached = await self._try_cache(request, corpus_version)
        if cached is not None:
            record_quiz_orchestration_metrics(
                outcome="success",
                retrieval_ms=retrieval_ms,
                generation_ms=0,
                validation_ms=0,
                registry_ms=0,
                evaluation_ms=0,
                total_ms=_ms(t0),
                questions_generated=len(
                    cached.payload.get("questions", []) if cached.payload else []
                ),
                questions_rejected=0,
                grounding_failures=0,
                citation_failures=0,
                duplicate_failures=0,
                deduplicated=True,
                grounding_score=cached.grounding_score,
                citation_coverage=cached.citation_coverage,
                artifact_version=cached.version,
            )
            return QuizGenerationResult(
                quiz=None, artifact=cached, deduplicated=True, evaluation_id=cached.evaluation_id
            )

        # 2 + 3. generation + validation, with one retry if nothing survives
        gen_ms_total = 0
        val_ms_total = 0
        tally = _ValidationTally()
        completion: LLMCompletion | None = None
        for _attempt in range(self._max_retries() + 1):
            completion, gen_ms = await self._generate(evidence, core)
            gen_ms_total += gen_ms
            t = time.perf_counter()
            tally = self._validate(parse_quiz_questions(completion.text), evidence, core)
            val_ms_total += _ms(t)
            if tally.questions:
                break

        if not tally.questions or completion is None:
            return self._refuse(
                request,
                core,
                "refused_all_rejected",
                retrieval_ms,
                t0,
                generation_ms=gen_ms_total,
                validation_ms=val_ms_total,
                tally=tally,
            )

        # 4. artifact (reused Quiz Engine builder)
        quiz = assemble_artifact(
            core,
            tally.questions,
            rejected_count=tally.rejected,
            provider=self._provider_name,
            model=self._model,
            prompt_version=PROMPT_VERSION,
        )
        citation_coverage = self._citation_coverage(tally.questions)

        # 5. registry persist (reused; never bypassed)
        t = time.perf_counter()
        reg = await self._persist(
            request, quiz, evidence, corpus_version, citation_coverage, completion
        )
        registry_ms = _ms(t)

        # 6. evaluation (auto-registered; never bypassed) — only for a fresh artifact
        t = time.perf_counter()
        evaluation_id: str | None = None
        if not reg.deduplicated:
            evaluation_id = await self._evaluate(
                reg.artifact.id, quiz, citation_coverage, reg.version
            )
        else:
            evaluation_id = reg.artifact.evaluation_id
        evaluation_ms = _ms(t)

        record_quiz_orchestration_metrics(
            outcome="success",
            retrieval_ms=retrieval_ms,
            generation_ms=gen_ms_total,
            validation_ms=val_ms_total,
            registry_ms=registry_ms,
            evaluation_ms=evaluation_ms,
            total_ms=_ms(t0),
            questions_generated=len(tally.questions),
            questions_rejected=tally.rejected,
            grounding_failures=tally.grounding_failures,
            citation_failures=tally.citation_failures,
            duplicate_failures=tally.duplicate_failures,
            deduplicated=reg.deduplicated,
            grounding_score=quiz.grounding_score,
            citation_coverage=citation_coverage,
            artifact_version=reg.version,
        )
        return QuizGenerationResult(
            quiz=quiz,
            artifact=reg.artifact,
            deduplicated=reg.deduplicated,
            evaluation_id=evaluation_id,
        )

    # --- steps -------------------------------------------------------------

    async def _generate(
        self, evidence: QuizEvidence, core: QuizRequest
    ) -> tuple[LLMCompletion, int]:
        prompt = build_quiz_prompt(evidence.block_texts, core)
        t = time.perf_counter()
        completion = await self._generator.generate(prompt.messages, self._config())
        return completion, _ms(t)

    def _validate(
        self, parsed: list[ParsedQuestion], evidence: QuizEvidence, core: QuizRequest
    ) -> _ValidationTally:
        tally = _ValidationTally()
        seen_prompts: set[str] = set()
        for pq in parsed:
            key = pq.prompt.strip().lower()
            if key in seen_prompts:  # duplicate detection
                tally.rejected += 1
                tally.duplicate_failures += 1
                continue
            outcome = validate_question(pq, evidence.block_texts, threshold=DEFAULT_THRESHOLD)
            if not outcome.kept:
                tally.rejected += 1
                if "citation" in outcome.reason:
                    tally.citation_failures += 1
                else:
                    tally.grounding_failures += 1
                continue
            citations = self._resolve_citations(pq, evidence)
            if not citations:  # defensive: no resolvable citation → reject
                tally.rejected += 1
                tally.citation_failures += 1
                continue
            seen_prompts.add(key)
            tally.questions.append(
                build_quiz_question(pq, citations, outcome.grounding_score, core)
            )
        return tally

    @staticmethod
    def _resolve_citations(pq: ParsedQuestion, evidence: QuizEvidence) -> list[Citation]:
        resolved: list[Citation] = []
        for marker in pq.cited_markers:
            citation = evidence.citation_for(marker)
            if citation is not None:
                resolved.append(citation)
        return resolved

    async def _try_cache(
        self, request: QuizGenerationRequest, corpus_version: str
    ) -> LearningArtifact | None:
        if self._cache is None:
            return None
        key = compute_cache_key(
            artifact_type=ArtifactType.QUIZ,
            logical_key=request.logical_key,
            corpus_version=corpus_version,
            prompt_version=PROMPT_VERSION,
            evaluation_version=EVALUATION_VERSION,
        )
        version = self._cache.get(key)
        if version is None:
            return None
        return await self._registry.find(request.logical_key, version)

    async def _persist(
        self,
        request: QuizGenerationRequest,
        quiz: QuizArtifact,
        evidence: QuizEvidence,
        corpus_version: str,
        citation_coverage: float,
        completion: LLMCompletion,
    ) -> RegisterResult:
        citation_ids = sorted({c.chunk_id for q in quiz.questions for c in q.citations})
        reg_input = RegisterInput(
            artifact_type=ArtifactType.QUIZ,
            logical_key=request.logical_key,
            institution_id=request.institution_id,
            corpus_version=corpus_version,
            prompt_version=PROMPT_VERSION,
            generator_version=GENERATOR_VERSION,
            evaluation_version=EVALUATION_VERSION,
            payload=quiz_to_payload(quiz),
            grounding_score=quiz.grounding_score,
            citation_coverage=citation_coverage,
            difficulty=request.difficulty.value,
            course=request.course,
            subject=request.subject,
            unit=request.unit,
            topic=request.topic,
            concept=request.concept,
            source_chunk_ids=citation_ids,
            source_document_version_ids=evidence.document_version_ids,
            citation_ids=citation_ids,
            generation_metadata={
                "provider": self._provider_name,
                "model": self._model,
                "prompt_tokens": completion.prompt_tokens,
                "completion_tokens": completion.completion_tokens,
            },
            learning_metadata={"topic": request.topic, "difficulty": request.difficulty.value},
        )
        return await self._registry.register(reg_input)

    async def _evaluate(
        self, artifact_id: uuid.UUID, quiz: QuizArtifact, citation_coverage: float, version: str
    ) -> str:
        evaluation_id = f"quiz-eval-{version}"
        quality_passed = quiz.grounding_score >= DEFAULT_THRESHOLD and citation_coverage >= 0.999
        await self._registry.validate(
            artifact_id,
            evaluation_id=evaluation_id,
            evaluation_result={
                "grounding_score": quiz.grounding_score,
                "citation_coverage": citation_coverage,
                "questions": quiz.generated_count,
                "rejected": quiz.rejected_count,
            },
            quality_passed=quality_passed,
            evaluation_version=EVALUATION_VERSION,
        )
        return evaluation_id

    # --- helpers -----------------------------------------------------------

    def _refuse(
        self,
        request: QuizGenerationRequest,
        core: QuizRequest,
        outcome: str,
        retrieval_ms: int,
        t0: float,
        *,
        generation_ms: int = 0,
        validation_ms: int = 0,
        tally: _ValidationTally | None = None,
    ) -> QuizGenerationResult:
        reason = "no_evidence" if outcome == "refused_no_evidence" else "all_rejected"
        rejected = tally.rejected if tally else 0
        quiz = assemble_artifact(
            core,
            [],
            rejected_count=rejected,
            provider=self._provider_name,
            model=self._model,
            prompt_version=PROMPT_VERSION,
            refused=True,
            reason=reason,
        )
        record_quiz_orchestration_metrics(
            outcome=outcome,
            retrieval_ms=retrieval_ms,
            generation_ms=generation_ms,
            validation_ms=validation_ms,
            registry_ms=0,
            evaluation_ms=0,
            total_ms=_ms(t0),
            questions_generated=0,
            questions_rejected=rejected,
            grounding_failures=tally.grounding_failures if tally else 0,
            citation_failures=tally.citation_failures if tally else 0,
            duplicate_failures=tally.duplicate_failures if tally else 0,
            deduplicated=False,
            grounding_score=0.0,
            citation_coverage=0.0,
        )
        return QuizGenerationResult(
            quiz=quiz, artifact=None, deduplicated=False, evaluation_id=None
        )

    @staticmethod
    def _citation_coverage(questions: list[QuizQuestion]) -> float:
        if not questions:
            return 0.0
        cited = sum(1 for q in questions if q.citations)
        return round(cited / len(questions), 4)

    @staticmethod
    def _corpus_version(evidence: QuizEvidence) -> str:
        material = "|".join(evidence.document_version_ids) or "empty"
        return hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]

    def _max_retries(self) -> int:
        return int(getattr(self._settings.generation, "max_retries", 1))

    def _config(self) -> GenerationConfig:
        g = self._settings.generation
        return GenerationConfig(
            temperature=g.temperature,
            top_p=g.top_p,
            max_output_tokens=g.max_output_tokens,
            timeout_ms=g.timeout_ms,
            grounding_threshold=g.grounding_threshold,
            max_retries=g.max_retries,
        )
