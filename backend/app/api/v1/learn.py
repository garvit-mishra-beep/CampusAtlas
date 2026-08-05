"""Quiz Engine API (`/api/v1/learn`) — the first end-to-end learning workflow.

Thin handlers: no business logic lives here. `POST /learn/quiz` delegates to the
`QuizOrchestratorService` (retrieval → generation → validation → registry →
evaluation → observability); `GET /learn/quizzes/{id}` reads a persisted, governed
artifact. Internal prompts and evidence text are never exposed; citation
enforcement and governance are never bypassed.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.v1.dependencies import CurrentActor
from app.core.dependencies import (
    EmbeddingProviderDep,
    LLMProviderDep,
    RerankerProviderDep,
    SessionDep,
    SettingsDep,
)
from app.core.exceptions import AppError, NotFoundError
from app.generation.types import Language
from app.learning.quiz_evidence import ContextEvidenceRetriever
from app.learning.quiz_orchestrator import QuizGenerationRequest, QuizOrchestratorService
from app.learning.flashcard_orchestrator import FlashcardGenerationRequest, FlashcardOrchestratorService
from app.learning.practice_orchestrator import PracticeGenerationRequest, PracticeOrchestratorService
from app.learning.registry_service import LearningArtifactRegistry
from app.learning.registry_types import ArtifactStatus, ArtifactType
from app.learning.types import Difficulty, QuestionType, BloomLevel
from app.models.learning import LearningArtifact
from app.services.generation_service import GenerationService

router = APIRouter(prefix="/learn", tags=["learn"])


# --- schemas ----------------------------------------------------------------


class QuizRequestBody(BaseModel):
    institution_id: uuid.UUID
    topic: str = Field(min_length=1, max_length=256)
    count: int = Field(default=5, ge=1, le=20)
    difficulty: Difficulty = Difficulty.MEDIUM
    question_types: list[QuestionType] = Field(
        default_factory=lambda: [QuestionType.MULTIPLE_CHOICE]
    )
    language: Language = Language.EN
    department: str | None = None
    course: str | None = None
    subject: str | None = None
    unit: str | None = None
    concept: str | None = None

    def to_domain(self) -> QuizGenerationRequest:
        return QuizGenerationRequest(
            institution_id=self.institution_id,
            topic=self.topic,
            count=self.count,
            difficulty=self.difficulty,
            question_types=tuple(self.question_types) or (QuestionType.MULTIPLE_CHOICE,),
            language=self.language,
            department=self.department,
            course=self.course,
            subject=self.subject,
            unit=self.unit,
            concept=self.concept,
        )


class QuizResponse(BaseModel):
    refused: bool
    reason: str | None = None
    artifact_id: str | None = None
    version: str | None = None
    questions: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    grounding_score: float = 0.0
    citation_coverage: float = 0.0
    evaluation_id: str | None = None
    lifecycle_status: str | None = None
    status: str | None = None
    created_at: str | None = None


def _response_from_artifact(artifact: LearningArtifact, *, refused: bool = False) -> QuizResponse:
    payload = artifact.payload or {}
    return QuizResponse(
        refused=refused,
        artifact_id=str(artifact.id),
        version=artifact.version,
        questions=payload.get("questions", []),
        metadata={
            "topic": artifact.topic,
            "difficulty": artifact.difficulty,
            "language": payload.get("language"),
        },
        grounding_score=artifact.grounding_score,
        citation_coverage=artifact.citation_coverage,
        evaluation_id=artifact.evaluation_id,
        lifecycle_status=artifact.lifecycle_state,
        status=artifact.status,
        created_at=artifact.created_at.isoformat() if artifact.created_at else None,
    )


class FlashcardRequestBody(BaseModel):
    institution_id: uuid.UUID
    topic: str = Field(min_length=1, max_length=256)
    count: int = Field(default=5, ge=1, le=20)
    difficulty: Difficulty = Difficulty.MEDIUM
    language: Language = Language.EN
    department: str | None = None
    course: str | None = None
    subject: str | None = None
    unit: str | None = None
    concept: str | None = None

    def to_domain(self) -> FlashcardGenerationRequest:
        return FlashcardGenerationRequest(
            institution_id=self.institution_id,
            topic=self.topic,
            count=self.count,
            difficulty=self.difficulty,
            language=self.language,
            department=self.department,
            course=self.course,
            subject=self.subject,
            unit=self.unit,
            concept=self.concept,
        )


class FlashcardResponse(BaseModel):
    refused: bool
    reason: str | None = None
    artifact_id: str | None = None
    version: str | None = None
    flashcards: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    grounding_score: float = 0.0
    citation_coverage: float = 0.0
    evaluation_id: str | None = None
    lifecycle_status: str | None = None
    status: str | None = None
    created_at: str | None = None


def _response_from_flashcard_artifact(
    artifact: LearningArtifact, *, refused: bool = False
) -> FlashcardResponse:
    payload = artifact.payload or {}
    return FlashcardResponse(
        refused=refused,
        artifact_id=str(artifact.id),
        version=artifact.version,
        flashcards=payload.get("flashcards", []),
        metadata={
            "topic": artifact.topic,
            "difficulty": artifact.difficulty,
            "language": payload.get("language"),
        },
        grounding_score=artifact.grounding_score,
        citation_coverage=artifact.citation_coverage,
        evaluation_id=artifact.evaluation_id,
        lifecycle_status=artifact.lifecycle_state,
        status=artifact.status,
        created_at=artifact.created_at.isoformat() if artifact.created_at else None,
    )


class PracticeRequestBody(BaseModel):
    institution_id: uuid.UUID
    topic: str = Field(min_length=1, max_length=256)
    bloom: BloomLevel
    count: int = Field(default=5, ge=1, le=20)
    question_types: list[QuestionType] = Field(
        default_factory=lambda: [QuestionType.SHORT_ANSWER]
    )
    language: Language = Language.EN
    department: str | None = None
    course: str | None = None
    subject: str | None = None
    unit: str | None = None
    concept: str | None = None

    def to_domain(self) -> PracticeGenerationRequest:
        return PracticeGenerationRequest(
            institution_id=self.institution_id,
            topic=self.topic,
            bloom=self.bloom,
            count=self.count,
            question_types=tuple(self.question_types) or (QuestionType.SHORT_ANSWER,),
            language=self.language,
            department=self.department,
            course=self.course,
            subject=self.subject,
            unit=self.unit,
            concept=self.concept,
        )


class PracticeResponse(BaseModel):
    refused: bool
    reason: str | None = None
    artifact_id: str | None = None
    version: str | None = None
    questions: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    grounding_score: float = 0.0
    citation_coverage: float = 0.0
    evaluation_id: str | None = None
    lifecycle_status: str | None = None
    status: str | None = None
    created_at: str | None = None


def _response_from_practice_artifact(
    artifact: LearningArtifact, *, refused: bool = False
) -> PracticeResponse:
    payload = artifact.payload or {}
    return PracticeResponse(
        refused=refused,
        artifact_id=str(artifact.id),
        version=artifact.version,
        questions=payload.get("questions", []),
        metadata={
            "topic": artifact.topic,
            "bloom": artifact.bloom,
            "language": payload.get("language"),
        },
        grounding_score=artifact.grounding_score,
        citation_coverage=artifact.citation_coverage,
        evaluation_id=artifact.evaluation_id,
        lifecycle_status=artifact.lifecycle_state,
        status=artifact.status,
        created_at=artifact.created_at.isoformat() if artifact.created_at else None,
    )


# --- orchestrator dependencies (overridable in tests) -----------------------


def get_quiz_orchestrator(
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
    llm: LLMProviderDep,
) -> QuizOrchestratorService:
    if llm is None:
        raise AppError(
            "Quiz generation is not enabled or configured.",
            code="generation_unavailable",
            status_code=503,
        )
    retriever = ContextEvidenceRetriever(
        session, settings=settings, embedding_provider=embedder, reranker_provider=reranker
    )
    return QuizOrchestratorService(
        session,
        settings=settings,
        retriever=retriever,
        generator=GenerationService(llm),
        provider_name=llm.name,
        model=llm.model,
    )


def get_flashcard_orchestrator(
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
    llm: LLMProviderDep,
) -> FlashcardOrchestratorService:
    if llm is None:
        raise AppError(
            "Flashcard generation is not enabled or configured.",
            code="generation_unavailable",
            status_code=503,
        )
    retriever = ContextEvidenceRetriever(
        session, settings=settings, embedding_provider=embedder, reranker_provider=reranker
    )
    return FlashcardOrchestratorService(
        session,
        settings=settings,
        retriever=retriever,
        generator=GenerationService(llm),
        provider_name=llm.name,
        model=llm.model,
    )


def get_practice_orchestrator(
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
    llm: LLMProviderDep,
) -> PracticeOrchestratorService:
    if llm is None:
        raise AppError(
            "Practice generation is not enabled or configured.",
            code="generation_unavailable",
            status_code=503,
        )
    retriever = ContextEvidenceRetriever(
        session, settings=settings, embedding_provider=embedder, reranker_provider=reranker
    )
    return PracticeOrchestratorService(
        session,
        settings=settings,
        retriever=retriever,
        generator=GenerationService(llm),
        provider_name=llm.name,
        model=llm.model,
    )


QuizOrchestratorDep = Annotated[QuizOrchestratorService, Depends(get_quiz_orchestrator)]
FlashcardOrchestratorDep = Annotated[FlashcardOrchestratorService, Depends(get_flashcard_orchestrator)]
PracticeOrchestratorDep = Annotated[PracticeOrchestratorService, Depends(get_practice_orchestrator)]


# --- endpoints --------------------------------------------------------------


@router.post("/quiz", response_model=QuizResponse)
async def generate_quiz(
    payload: QuizRequestBody,
    _actor: CurrentActor,
    orchestrator: QuizOrchestratorDep,
) -> QuizResponse:
    result = await orchestrator.generate_quiz(payload.to_domain())
    if result.artifact is None:
        reason = result.quiz.reason if result.quiz else "no_evidence"
        return QuizResponse(refused=True, reason=reason)
    response = _response_from_artifact(result.artifact)
    response.evaluation_id = result.evaluation_id or response.evaluation_id
    return response


@router.get("/quizzes/{artifact_id}", response_model=QuizResponse)
async def get_quiz(
    artifact_id: uuid.UUID,
    _actor: CurrentActor,
    session: SessionDep,
) -> QuizResponse:
    registry = LearningArtifactRegistry(session)
    artifact = await registry.get(artifact_id)
    if artifact is None or artifact.artifact_type != ArtifactType.QUIZ.value:
        raise NotFoundError("Quiz not found.")
    artifact = await registry.reconcile_governance(artifact_id)
    if artifact.status == ArtifactStatus.INVALID.value:
        raise AppError(
            "This quiz is no longer valid: a source document has been superseded or retired.",
            code="artifact_invalidated",
            status_code=409,
        )
    return _response_from_artifact(artifact)


@router.post("/flashcard", response_model=FlashcardResponse)
async def generate_flashcards(
    payload: FlashcardRequestBody,
    _actor: CurrentActor,
    orchestrator: FlashcardOrchestratorDep,
) -> FlashcardResponse:
    result = await orchestrator.generate_flashcards(payload.to_domain())
    if result.artifact is None:
        reason = result.deck.reason if result.deck else "no_evidence"
        return FlashcardResponse(refused=True, reason=reason)
    response = _response_from_flashcard_artifact(result.artifact)
    response.evaluation_id = result.evaluation_id or response.evaluation_id
    return response


@router.get("/flashcards/{artifact_id}", response_model=FlashcardResponse)
async def get_flashcard(
    artifact_id: uuid.UUID,
    _actor: CurrentActor,
    session: SessionDep,
) -> FlashcardResponse:
    registry = LearningArtifactRegistry(session)
    artifact = await registry.get(artifact_id)
    if artifact is None or artifact.artifact_type != ArtifactType.FLASHCARD.value:
        raise NotFoundError("Flashcard not found.")
    artifact = await registry.reconcile_governance(artifact_id)
    if artifact.status == ArtifactStatus.INVALID.value:
        raise AppError(
            "This flashcard deck is no longer valid: a source document has been superseded or retired.",
            code="artifact_invalidated",
            status_code=409,
        )
    return _response_from_flashcard_artifact(artifact)


@router.post("/practice", response_model=PracticeResponse)
async def generate_practice(
    payload: PracticeRequestBody,
    _actor: CurrentActor,
    orchestrator: PracticeOrchestratorDep,
) -> PracticeResponse:
    result = await orchestrator.generate_practice(payload.to_domain())
    if result.artifact is None:
        reason = result.practice.reason if result.practice else "no_evidence"
        return PracticeResponse(refused=True, reason=reason)
    response = _response_from_practice_artifact(result.artifact)
    response.evaluation_id = result.evaluation_id or response.evaluation_id
    return response


@router.get("/practice/{artifact_id}", response_model=PracticeResponse)
async def get_practice(
    artifact_id: uuid.UUID,
    _actor: CurrentActor,
    session: SessionDep,
) -> PracticeResponse:
    registry = LearningArtifactRegistry(session)
    artifact = await registry.get(artifact_id)
    if artifact is None or artifact.artifact_type != ArtifactType.PRACTICE.value:
        raise NotFoundError("Practice questions not found.")
    artifact = await registry.reconcile_governance(artifact_id)
    if artifact.status == ArtifactStatus.INVALID.value:
        raise AppError(
            "These practice questions are no longer valid: a source document has been superseded or retired.",
            code="artifact_invalidated",
            status_code=409,
        )
    return _response_from_practice_artifact(artifact)
