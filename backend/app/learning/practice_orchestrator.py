"""PracticeOrchestratorService — handles the end-to-end practice questions workflow.

Student request → retrieval → context → prompt → generation → parse → grounding +
citation + schema validation → artifact → registry → evaluation → metrics.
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
from app.generation.grounding import content_tokens
from app.generation.types import GenerationConfig, Language, LLMCompletion, LLMMessage
from app.learning.orchestrator_metrics import record_practice_orchestration_metrics
from app.learning.practice_parser import ParsedPracticeQuestion, parse_practice_questions
from app.learning.quiz_evidence import EvidenceRetriever, QuizEvidence
from app.learning.quiz_payload import practice_to_payload
from app.learning.practice_prompt import PROMPT_VERSION, build_practice_prompt
from app.learning.registry_cache import InMemoryArtifactCache
from app.learning.registry_service import LearningArtifactRegistry, RegisterInput, RegisterResult
from app.learning.registry_types import ArtifactType, compute_cache_key
from app.learning.types import (
    Difficulty,
    PracticeQuestion,
    PracticeArtifact,
    PracticeRequest,
    LearningMetadata,
    BloomLevel,
    estimate_seconds,
    QuestionType,
)
from app.models.learning import LearningArtifact

GENERATOR_VERSION = "practice-orchestrator-v1"
EVALUATION_VERSION = "practice-eval-v1"
DEFAULT_THRESHOLD = 0.5


class Generator(Protocol):
    async def generate(
        self, messages: list[LLMMessage], config: GenerationConfig
    ) -> LLMCompletion: ...


@dataclass(frozen=True, slots=True)
class PracticeGenerationRequest:
    institution_id: uuid.UUID
    topic: str
    bloom: BloomLevel
    count: int = 5
    question_types: tuple[QuestionType, ...] = (QuestionType.SHORT_ANSWER,)
    language: Language = Language.EN
    department: str | None = None
    course: str | None = None
    subject: str | None = None
    unit: str | None = None
    concept: str | None = None

    def to_core_request(self) -> PracticeRequest:
        return PracticeRequest(
            institution_id=str(self.institution_id),
            topic=self.topic,
            bloom=self.bloom,
            count=self.count,
            question_types=self.question_types,
            language=self.language,
        )

    @property
    def logical_key(self) -> str:
        types_str = "-".join(t.value for t in self.question_types)
        return f"practice:{self.institution_id}:{self.topic.lower().strip()}:{self.bloom.value}:{types_str}"


@dataclass(frozen=True, slots=True)
class PracticeGenerationResult:
    practice: PracticeArtifact | None  # None on a cache hit
    artifact: LearningArtifact | None  # None when refused
    deduplicated: bool
    evaluation_id: str | None


@dataclass(slots=True)
class _ValidationTally:
    questions: list[PracticeQuestion] = field(default_factory=list)
    rejected: int = 0
    grounding_failures: int = 0
    citation_failures: int = 0
    duplicate_failures: int = 0


@dataclass(frozen=True, slots=True)
class ValidationOutcome:
    kept: bool
    grounding_score: float
    reason: str


def _tokens(text: str) -> set[str]:
    return set(content_tokens(text))


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def validate_practice_question(
    question: ParsedPracticeQuestion,
    block_texts: list[str],
    *,
    threshold: float = DEFAULT_THRESHOLD,
) -> ValidationOutcome:
    n = len(block_texts)

    if not question.cited_markers:
        return ValidationOutcome(False, 0.0, "missing_citation")
    if any(m < 1 or m > n for m in question.cited_markers):
        return ValidationOutcome(False, 0.0, "fabricated_citation")

    # MCQ validation
    if question.type is QuestionType.MULTIPLE_CHOICE:
        if len(question.options) < 2:
            return ValidationOutcome(False, 0.0, "too_few_options")
        answer_norm = question.correct_answer.strip().lower()
        option_texts = {o.text.strip().lower() for o in question.options}
        option_ids = {o.id.strip().lower() for o in question.options}
        if answer_norm not in option_texts and answer_norm not in option_ids:
            return ValidationOutcome(False, 0.0, "answer_not_in_options")

    # Coding validation
    if question.type is QuestionType.CODING:
        if not question.code_template:
            return ValidationOutcome(False, 0.0, "missing_code_template")
        if not question.test_cases:
            return ValidationOutcome(False, 0.0, "missing_test_cases")

    cited_tokens: set[str] = set()
    for m in question.cited_markers:
        cited_tokens |= _tokens(block_texts[m - 1])

    explanation_tokens = _tokens(question.explanation)
    if not explanation_tokens:
        return ValidationOutcome(False, 0.0, "empty_explanation")

    overlap = len(explanation_tokens & cited_tokens) / len(explanation_tokens)
    score = round(overlap, 4)
    if overlap < threshold:
        return ValidationOutcome(False, score, "insufficient_grounding")

    return ValidationOutcome(True, score, "ok")


class PracticeOrchestratorService:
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

    async def generate_practice(
        self, request: PracticeGenerationRequest
    ) -> PracticeGenerationResult:
        t0 = time.perf_counter()
        core = request.to_core_request()

        # 1. Retrieval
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

        # Cache check
        cached = await self._try_cache(request, corpus_version)
        if cached is not None:
            record_practice_orchestration_metrics(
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
            return PracticeGenerationResult(
                practice=None,
                artifact=cached,
                deduplicated=True,
                evaluation_id=cached.evaluation_id,
            )

        # 2 + 3. Generation + Validation (1 retry)
        gen_ms_total = 0
        val_ms_total = 0
        tally = _ValidationTally()
        completion: LLMCompletion | None = None
        for _attempt in range(2):  # max_retries = 1
            completion, gen_ms = await self._generate(evidence, core)
            gen_ms_total += gen_ms
            t = time.perf_counter()
            tally = self._validate(parse_practice_questions(completion.text), evidence, core)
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

        # 4. Assembling artifact
        practice = self._assemble_artifact(
            core,
            tally.questions,
            rejected_count=tally.rejected,
            provider=self._provider_name,
            model=self._model,
            prompt_version=PROMPT_VERSION,
        )
        citation_coverage = self._citation_coverage(tally.questions)

        # 5. Registry Persistence
        t = time.perf_counter()
        reg = await self._persist(
            request, practice, evidence, corpus_version, citation_coverage, completion
        )
        registry_ms = _ms(t)

        # 6. Evaluation Linkage
        t = time.perf_counter()
        if not reg.deduplicated:
            evaluation_id = await self._evaluate(
                reg.artifact.id, practice, citation_coverage, reg.version
            )
        else:
            evaluation_id = reg.artifact.evaluation_id
        evaluation_ms = _ms(t)

        record_practice_orchestration_metrics(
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
            grounding_score=practice.grounding_score,
            citation_coverage=citation_coverage,
            artifact_version=reg.version,
        )

        return PracticeGenerationResult(
            practice=practice,
            artifact=reg.artifact,
            deduplicated=reg.deduplicated,
            evaluation_id=evaluation_id,
        )

    def _refuse(
        self,
        request: PracticeGenerationRequest,
        core: PracticeRequest,
        outcome: str,
        retrieval_ms: int,
        t0: float,
        *,
        generation_ms: int = 0,
        validation_ms: int = 0,
        tally: _ValidationTally | None = None,
    ) -> PracticeGenerationResult:
        record_practice_orchestration_metrics(
            outcome=outcome,
            retrieval_ms=retrieval_ms,
            generation_ms=generation_ms,
            validation_ms=validation_ms,
            registry_ms=0,
            evaluation_ms=0,
            total_ms=_ms(t0),
            questions_generated=0,
            questions_rejected=tally.rejected if tally else 0,
            grounding_failures=tally.grounding_failures if tally else 0,
            citation_failures=tally.citation_failures if tally else 0,
            duplicate_failures=tally.duplicate_failures if tally else 0,
            deduplicated=False,
            grounding_score=0.0,
            citation_coverage=0.0,
        )
        refused = PracticeArtifact(
            topic=request.topic,
            institution_id=str(request.institution_id),
            language=request.language,
            bloom=request.bloom,
            questions=[],
            requested_count=request.count,
            generated_count=0,
            rejected_count=tally.rejected if tally else 0,
            grounding_score=0.0,
            version="",
            refused=True,
            reason=outcome,
        )
        return PracticeGenerationResult(
            practice=refused, artifact=None, deduplicated=False, evaluation_id=None
        )

    async def _try_cache(
        self, request: PracticeGenerationRequest, corpus_version: str
    ) -> LearningArtifact | None:
        if self._cache is None:
            return None
        key = compute_cache_key(
            artifact_type=ArtifactType.PRACTICE,
            logical_key=request.logical_key,
            corpus_version=corpus_version,
            prompt_version=PROMPT_VERSION,
            evaluation_version=EVALUATION_VERSION,
        )
        version = self._cache.get(key)
        if version is None:
            return None
        return await self._registry.find(request.logical_key, version)

    def _corpus_version(self, evidence: QuizEvidence) -> str:
        versions = sorted(
            list(
                {
                    c.document_version_id
                    for row in evidence.block_citations
                    for c in row
                    if c.document_version_id
                }
            )
        )
        return hashlib.sha256("".join(versions).encode("utf-8")).hexdigest()[:16]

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

    async def _generate(
        self, evidence: QuizEvidence, request: PracticeRequest
    ) -> tuple[LLMCompletion, int]:
        prompt = build_practice_prompt(evidence.block_texts, request)
        t = time.perf_counter()
        completion = await self._generator.generate(prompt.messages, self._config())
        return completion, _ms(t)

    def _validate(
        self, raw: list[ParsedPracticeQuestion], evidence: QuizEvidence, request: PracticeRequest
    ) -> _ValidationTally:
        tally = _ValidationTally()
        seen_prompts: set[str] = set()

        for idx, item in enumerate(raw):
            norm_prompt = item.prompt.strip().lower()
            if norm_prompt in seen_prompts:
                tally.rejected += 1
                tally.duplicate_failures += 1
                continue

            outcome = validate_practice_question(item, evidence.block_texts)
            if not outcome.kept:
                tally.rejected += 1
                if outcome.reason == "insufficient_grounding":
                    tally.grounding_failures += 1
                else:
                    tally.citation_failures += 1
                continue

            # Build Citation objects
            resolved_citations: list[Citation] = []
            for marker in item.cited_markers:
                resolved_citations.extend(evidence.block_citations[marker - 1])

            # Learning Metadata (Practice uses Difficulty.MEDIUM mapping from Bloom)
            metadata = LearningMetadata(
                topic=request.topic,
                difficulty=Difficulty.MEDIUM,
                bloom=item.bloom,
                estimated_seconds=estimate_seconds(item.bloom, item.type),
                grounding_score=outcome.grounding_score,
                citation_ids=[c.chunk_id for c in resolved_citations if c.chunk_id],
                learning_objective=item.learning_objective,
            )

            question = PracticeQuestion(
                id=f"question-{idx + 1}",
                type=item.type,
                prompt=item.prompt,
                correct_answer=item.correct_answer,
                explanation=item.explanation,
                citations=resolved_citations,
                metadata=metadata,
                options=item.options or None,
                code_template=item.code_template,
                test_cases=item.test_cases,
            )
            tally.questions.append(question)
            seen_prompts.add(norm_prompt)

        return tally

    def _assemble_artifact(
        self,
        request: PracticeRequest,
        questions: list[PracticeQuestion],
        *,
        rejected_count: int,
        provider: str,
        model: str,
        prompt_version: str,
    ) -> PracticeArtifact:
        mean_score = (
            sum(q.metadata.grounding_score for q in questions) / len(questions)
            if questions
            else 0.0
        )
        # Content hash of questions
        payload_data = [f"{q.prompt}|{q.correct_answer}" for q in questions]
        content_hash = hashlib.sha256("".join(payload_data).encode("utf-8")).hexdigest()

        return PracticeArtifact(
            topic=request.topic,
            institution_id=request.institution_id,
            language=request.language,
            bloom=request.bloom,
            questions=questions,
            requested_count=request.count,
            generated_count=len(questions),
            rejected_count=rejected_count,
            grounding_score=round(mean_score, 4),
            version=content_hash,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
        )

    def _citation_coverage(self, questions: list[PracticeQuestion]) -> float:
        if not questions:
            return 0.0
        cited = sum(1 for q in questions if q.citations)
        return round(cited / len(questions), 4)

    async def _persist(
        self,
        request: PracticeGenerationRequest,
        practice: PracticeArtifact,
        evidence: QuizEvidence,
        corpus_version: str,
        citation_coverage: float,
        completion: LLMCompletion,
    ) -> RegisterResult:
        payload = practice_to_payload(practice)
        source_doc_ids = sorted(
            list(
                {
                    c.document_version_id
                    for row in evidence.block_citations
                    for c in row
                    if c.document_version_id
                }
            )
        )
        source_chunk_ids = sorted(
            list({c.chunk_id for row in evidence.block_citations for c in row if c.chunk_id})
        )
        citation_ids = sorted(
            list({c.chunk_id for q in practice.questions for c in q.citations if c.chunk_id})
        )

        key = compute_cache_key(
            artifact_type=ArtifactType.PRACTICE,
            logical_key=request.logical_key,
            corpus_version=corpus_version,
            prompt_version=PROMPT_VERSION,
            evaluation_version=EVALUATION_VERSION,
        )
        reg_input = RegisterInput(
            artifact_type=ArtifactType.PRACTICE,
            logical_key=request.logical_key,
            institution_id=request.institution_id,
            corpus_version=corpus_version,
            prompt_version=PROMPT_VERSION,
            generator_version=GENERATOR_VERSION,
            payload=payload,
            evaluation_version=EVALUATION_VERSION,
            grounding_score=practice.grounding_score,
            citation_coverage=citation_coverage,
            bloom=request.bloom.value,
            course=request.course,
            subject=request.subject,
            unit=request.unit,
            topic=request.topic,
            concept=request.concept,
            source_document_version_ids=source_doc_ids,
            source_chunk_ids=source_chunk_ids,
            citation_ids=citation_ids,
            generation_metadata={
                "provider": self._provider_name,
                "model": self._model,
                "prompt_tokens": completion.prompt_tokens,
                "completion_tokens": completion.completion_tokens,
            },
        )
        reg = await self._registry.register(reg_input)
        if self._cache and not reg.deduplicated:
            self._cache.set(key, reg.version)
        return reg

    async def _evaluate(
        self,
        artifact_id: uuid.UUID,
        practice: PracticeArtifact,
        citation_coverage: float,
        version: str,
    ) -> str:
        evaluation_id = f"pr-eval-{version}"
        quality_passed = (
            practice.grounding_score >= DEFAULT_THRESHOLD and citation_coverage >= 0.999
        )
        await self._registry.validate(
            artifact_id,
            evaluation_id=evaluation_id,
            evaluation_result={
                "grounding_score": practice.grounding_score,
                "citation_coverage": citation_coverage,
                "questions": practice.generated_count,
                "rejected": practice.rejected_count,
            },
            quality_passed=quality_passed,
            evaluation_version=EVALUATION_VERSION,
        )
        return evaluation_id
