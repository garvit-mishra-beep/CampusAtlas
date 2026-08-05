"""FlashcardOrchestratorService — handles the end-to-end flashcard generation workflow.

Student request → retrieval → context → prompt → generation → parse → grounding +
citation + duplicate validation → artifact → registry → evaluation → metrics.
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
from app.learning.orchestrator_metrics import record_flashcard_orchestration_metrics
from app.learning.flashcard_parser import ParsedFlashcard, parse_flashcards
from app.learning.quiz_evidence import EvidenceRetriever, QuizEvidence
from app.learning.quiz_payload import flashcard_to_payload
from app.learning.flashcard_prompt import PROMPT_VERSION, build_flashcard_prompt
from app.learning.registry_cache import InMemoryArtifactCache
from app.learning.registry_service import LearningArtifactRegistry, RegisterInput, RegisterResult
from app.learning.registry_types import ArtifactType, compute_cache_key
from app.learning.types import (
    Difficulty,
    Flashcard,
    FlashcardArtifact,
    FlashcardRequest,
    LearningMetadata,
    BloomLevel,
    estimate_seconds,
    QuestionType,
)
from app.models.learning import LearningArtifact

GENERATOR_VERSION = "flashcard-orchestrator-v1"
EVALUATION_VERSION = "flashcard-eval-v1"
DEFAULT_THRESHOLD = 0.5


class Generator(Protocol):
    async def generate(
        self, messages: list[LLMMessage], config: GenerationConfig
    ) -> LLMCompletion: ...


@dataclass(frozen=True, slots=True)
class FlashcardGenerationRequest:
    institution_id: uuid.UUID
    topic: str
    count: int = 5
    difficulty: Difficulty = Difficulty.MEDIUM
    language: Language = Language.EN
    department: str | None = None
    course: str | None = None
    subject: str | None = None
    unit: str | None = None
    concept: str | None = None

    def to_core_request(self) -> FlashcardRequest:
        return FlashcardRequest(
            institution_id=str(self.institution_id),
            topic=self.topic,
            count=self.count,
            difficulty=self.difficulty,
            language=self.language,
        )

    @property
    def logical_key(self) -> str:
        return (
            f"flashcard:{self.institution_id}:{self.topic.lower().strip()}:{self.difficulty.value}"
        )


@dataclass(frozen=True, slots=True)
class FlashcardGenerationResult:
    deck: FlashcardArtifact | None  # None on a cache hit
    artifact: LearningArtifact | None  # None when refused
    deduplicated: bool
    evaluation_id: str | None


@dataclass(slots=True)
class _ValidationTally:
    cards: list[Flashcard] = field(default_factory=list)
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


def validate_flashcard(
    card: ParsedFlashcard, block_texts: list[str], *, threshold: float = DEFAULT_THRESHOLD
) -> ValidationOutcome:
    n = len(block_texts)

    if not card.cited_markers:
        return ValidationOutcome(False, 0.0, "missing_citation")
    if any(m < 1 or m > n for m in card.cited_markers):
        return ValidationOutcome(False, 0.0, "fabricated_citation")

    cited_tokens: set[str] = set()
    for m in card.cited_markers:
        cited_tokens |= _tokens(block_texts[m - 1])

    explanation_tokens = _tokens(card.explanation)
    if not explanation_tokens:
        return ValidationOutcome(False, 0.0, "empty_explanation")

    overlap = len(explanation_tokens & cited_tokens) / len(explanation_tokens)
    score = round(overlap, 4)
    if overlap < threshold:
        return ValidationOutcome(False, score, "insufficient_grounding")

    return ValidationOutcome(True, score, "ok")


class FlashcardOrchestratorService:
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

    async def generate_flashcards(
        self, request: FlashcardGenerationRequest
    ) -> FlashcardGenerationResult:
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
            record_flashcard_orchestration_metrics(
                outcome="success",
                retrieval_ms=retrieval_ms,
                generation_ms=0,
                validation_ms=0,
                registry_ms=0,
                evaluation_ms=0,
                total_ms=_ms(t0),
                cards_generated=len(cached.payload.get("flashcards", []) if cached.payload else []),
                cards_rejected=0,
                grounding_failures=0,
                citation_failures=0,
                duplicate_failures=0,
                deduplicated=True,
                grounding_score=cached.grounding_score,
                citation_coverage=cached.citation_coverage,
                artifact_version=cached.version,
            )
            return FlashcardGenerationResult(
                deck=None,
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
            tally = self._validate(parse_flashcards(completion.text), evidence, core)
            val_ms_total += _ms(t)
            if tally.cards:
                break

        if not tally.cards or completion is None:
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

        # 4. Assembling deck
        deck = self._assemble_artifact(
            core,
            tally.cards,
            rejected_count=tally.rejected,
            provider=self._provider_name,
            model=self._model,
            prompt_version=PROMPT_VERSION,
        )
        citation_coverage = self._citation_coverage(tally.cards)

        # 5. Registry Persistence
        t = time.perf_counter()
        reg = await self._persist(
            request, deck, evidence, corpus_version, citation_coverage, completion
        )
        registry_ms = _ms(t)

        # 6. Evaluation Linkage
        t = time.perf_counter()
        if not reg.deduplicated:
            evaluation_id = await self._evaluate(
                reg.artifact.id, deck, citation_coverage, reg.version
            )
        else:
            evaluation_id = reg.artifact.evaluation_id
        evaluation_ms = _ms(t)

        record_flashcard_orchestration_metrics(
            outcome="success",
            retrieval_ms=retrieval_ms,
            generation_ms=gen_ms_total,
            validation_ms=val_ms_total,
            registry_ms=registry_ms,
            evaluation_ms=evaluation_ms,
            total_ms=_ms(t0),
            cards_generated=len(tally.cards),
            cards_rejected=tally.rejected,
            grounding_failures=tally.grounding_failures,
            citation_failures=tally.citation_failures,
            duplicate_failures=tally.duplicate_failures,
            deduplicated=reg.deduplicated,
            grounding_score=deck.grounding_score,
            citation_coverage=citation_coverage,
            artifact_version=reg.version,
        )

        return FlashcardGenerationResult(
            deck=deck,
            artifact=reg.artifact,
            deduplicated=reg.deduplicated,
            evaluation_id=evaluation_id,
        )

    def _refuse(
        self,
        request: FlashcardGenerationRequest,
        core: FlashcardRequest,
        outcome: str,
        retrieval_ms: int,
        t0: float,
        *,
        generation_ms: int = 0,
        validation_ms: int = 0,
        tally: _ValidationTally | None = None,
    ) -> FlashcardGenerationResult:
        record_flashcard_orchestration_metrics(
            outcome=outcome,
            retrieval_ms=retrieval_ms,
            generation_ms=generation_ms,
            validation_ms=validation_ms,
            registry_ms=0,
            evaluation_ms=0,
            total_ms=_ms(t0),
            cards_generated=0,
            cards_rejected=tally.rejected if tally else 0,
            grounding_failures=tally.grounding_failures if tally else 0,
            citation_failures=tally.citation_failures if tally else 0,
            duplicate_failures=tally.duplicate_failures if tally else 0,
            deduplicated=False,
            grounding_score=0.0,
            citation_coverage=0.0,
        )
        refused = FlashcardArtifact(
            topic=request.topic,
            institution_id=str(request.institution_id),
            language=request.language,
            difficulty=request.difficulty,
            flashcards=[],
            requested_count=request.count,
            generated_count=0,
            rejected_count=tally.rejected if tally else 0,
            grounding_score=0.0,
            version="",
            refused=True,
            reason=outcome,
        )
        return FlashcardGenerationResult(
            deck=refused, artifact=None, deduplicated=False, evaluation_id=None
        )

    async def _try_cache(
        self, request: FlashcardGenerationRequest, corpus_version: str
    ) -> LearningArtifact | None:
        if self._cache is None:
            return None
        key = compute_cache_key(
            artifact_type=ArtifactType.FLASHCARD,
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
        self, evidence: QuizEvidence, request: FlashcardRequest
    ) -> tuple[LLMCompletion, int]:
        prompt = build_flashcard_prompt(evidence.block_texts, request)
        t = time.perf_counter()
        completion = await self._generator.generate(prompt.messages, self._config())
        return completion, _ms(t)

    def _validate(
        self, raw: list[ParsedFlashcard], evidence: QuizEvidence, request: FlashcardRequest
    ) -> _ValidationTally:
        tally = _ValidationTally()
        seen_prompts: set[str] = set()

        for idx, item in enumerate(raw):
            norm_front = item.front.strip().lower()
            if norm_front in seen_prompts:
                tally.rejected += 1
                tally.duplicate_failures += 1
                continue

            outcome = validate_flashcard(item, evidence.block_texts)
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

            # Learning Metadata
            metadata = LearningMetadata(
                topic=request.topic,
                difficulty=request.difficulty,
                bloom=item.bloom,
                estimated_seconds=estimate_seconds(item.bloom, QuestionType.SHORT_ANSWER),
                grounding_score=outcome.grounding_score,
                citation_ids=[c.chunk_id for c in resolved_citations if c.chunk_id],
                learning_objective=item.learning_objective,
            )

            card = Flashcard(
                id=f"card-{idx + 1}",
                front=item.front,
                back=item.back,
                explanation=item.explanation,
                citations=resolved_citations,
                metadata=metadata,
            )
            tally.cards.append(card)
            seen_prompts.add(norm_front)

        return tally

    def _assemble_artifact(
        self,
        request: FlashcardRequest,
        cards: list[Flashcard],
        *,
        rejected_count: int,
        provider: str,
        model: str,
        prompt_version: str,
    ) -> FlashcardArtifact:
        mean_score = sum(c.metadata.grounding_score for c in cards) / len(cards) if cards else 0.0
        # Unique content hash based on front/back pairs
        payload_data = [f"{c.front}|{c.back}" for c in cards]
        content_hash = hashlib.sha256("".join(payload_data).encode("utf-8")).hexdigest()

        return FlashcardArtifact(
            topic=request.topic,
            institution_id=request.institution_id,
            language=request.language,
            difficulty=request.difficulty,
            flashcards=cards,
            requested_count=request.count,
            generated_count=len(cards),
            rejected_count=rejected_count,
            grounding_score=round(mean_score, 4),
            version=content_hash,
            provider=provider,
            model=model,
            prompt_version=prompt_version,
        )

    def _citation_coverage(self, cards: list[Flashcard]) -> float:
        if not cards:
            return 0.0
        cited = sum(1 for c in cards if c.citations)
        return round(cited / len(cards), 4)

    async def _persist(
        self,
        request: FlashcardGenerationRequest,
        deck: FlashcardArtifact,
        evidence: QuizEvidence,
        corpus_version: str,
        citation_coverage: float,
        completion: LLMCompletion,
    ) -> RegisterResult:
        payload = flashcard_to_payload(deck)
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
            list({c.chunk_id for card in deck.flashcards for c in card.citations if c.chunk_id})
        )

        key = compute_cache_key(
            artifact_type=ArtifactType.FLASHCARD,
            logical_key=request.logical_key,
            corpus_version=corpus_version,
            prompt_version=PROMPT_VERSION,
            evaluation_version=EVALUATION_VERSION,
        )

        reg_input = RegisterInput(
            artifact_type=ArtifactType.FLASHCARD,
            logical_key=request.logical_key,
            institution_id=request.institution_id,
            corpus_version=corpus_version,
            prompt_version=PROMPT_VERSION,
            generator_version=GENERATOR_VERSION,
            payload=payload,
            evaluation_version=EVALUATION_VERSION,
            grounding_score=deck.grounding_score,
            citation_coverage=citation_coverage,
            difficulty=request.difficulty.value,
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
        deck: FlashcardArtifact,
        citation_coverage: float,
        version: str,
    ) -> str:
        evaluation_id = f"fc-eval-{version}"
        quality_passed = deck.grounding_score >= DEFAULT_THRESHOLD and citation_coverage >= 0.999
        await self._registry.validate(
            artifact_id,
            evaluation_id=evaluation_id,
            evaluation_result={
                "grounding_score": deck.grounding_score,
                "citation_coverage": citation_coverage,
                "cards": deck.generated_count,
                "rejected": deck.rejected_count,
            },
            quality_passed=quality_passed,
            evaluation_version=EVALUATION_VERSION,
        )
        return evaluation_id
