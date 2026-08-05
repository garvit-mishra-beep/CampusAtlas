"""Learning Intelligence Engine — domain types.

Free of SQLAlchemy and any provider SDK. A `QuizQuestion` carries its correct
answer, explanation, resolved citations, and learning metadata; it is only ever
constructed for questions that passed the grounding + citation gate, so an
unsupported question cannot exist as a value here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from app.context.types import Citation
from app.generation.types import Language


class QuestionType(StrEnum):
    MULTIPLE_CHOICE = "multiple_choice"
    TRUE_FALSE = "true_false"
    FILL_BLANK = "fill_blank"
    SHORT_ANSWER = "short_answer"
    LONG_ANSWER = "long_answer"
    NUMERICAL = "numerical"
    ASSERTION_REASON = "assertion_reason"
    CODING = "coding"


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    CHALLENGE = "challenge"
    EXAM = "exam"


class BloomLevel(StrEnum):
    REMEMBER = "remember"
    UNDERSTAND = "understand"
    APPLY = "apply"
    ANALYZE = "analyze"
    EVALUATE = "evaluate"
    CREATE = "create"


# Rough per-Bloom answering time (seconds) — a deterministic estimate, not a guess.
_BLOOM_SECONDS: dict[BloomLevel, int] = {
    BloomLevel.REMEMBER: 30,
    BloomLevel.UNDERSTAND: 45,
    BloomLevel.APPLY: 60,
    BloomLevel.ANALYZE: 90,
    BloomLevel.EVALUATE: 120,
    BloomLevel.CREATE: 180,
}


def estimate_seconds(bloom: BloomLevel, question_type: QuestionType) -> int:
    """Deterministic time estimate from Bloom level + question type."""
    base = _BLOOM_SECONDS[bloom]
    if question_type in (QuestionType.LONG_ANSWER, QuestionType.ASSERTION_REASON, QuestionType.CODING):
        base += 60
    if question_type is QuestionType.TRUE_FALSE:
        base = max(15, base - 20)
    return base


@dataclass(frozen=True, slots=True)
class QuizOption:
    id: str  # "a", "b", …
    text: str


@dataclass(frozen=True, slots=True)
class LearningMetadata:
    """Metadata attached to every learning artifact. Concept-graph fields are
    optional because no concept API exists yet (audited); they populate once one
    does, without changing this shape."""

    topic: str
    difficulty: Difficulty
    bloom: BloomLevel
    estimated_seconds: int
    grounding_score: float
    citation_ids: list[str]
    learning_objective: str | None = None
    concept_id: str | None = None
    topic_id: str | None = None
    course_id: str | None = None
    prerequisites: list[str] = field(default_factory=list)
    related_concepts: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class QuizQuestion:
    id: str
    type: QuestionType
    prompt: str
    correct_answer: str
    explanation: str
    citations: list[Citation]
    metadata: LearningMetadata
    options: list[QuizOption] | None = None  # required for multiple_choice


@dataclass(frozen=True, slots=True)
class QuizRequest:
    institution_id: str
    topic: str
    count: int = 5
    difficulty: Difficulty = Difficulty.MEDIUM
    question_types: tuple[QuestionType, ...] = (QuestionType.MULTIPLE_CHOICE,)
    language: Language = Language.EN


@dataclass(frozen=True, slots=True)
class QuizArtifact:
    """A versioned, grounded quiz — reproducible from the same corpus + request."""

    topic: str
    institution_id: str
    language: Language
    difficulty: Difficulty
    questions: list[QuizQuestion]
    requested_count: int
    generated_count: int
    rejected_count: int
    grounding_score: float  # mean across kept questions
    version: str  # content hash — same inputs → same version
    provider: str = ""
    model: str = ""
    prompt_version: str = ""
    refused: bool = False  # true when the topic isn't in the governed corpus
    reason: str | None = None


# --- Phase 17 Flashcard Engine domain classes ---

@dataclass(frozen=True, slots=True)
class Flashcard:
    id: str
    front: str
    back: str
    explanation: str
    citations: list[Citation]
    metadata: LearningMetadata


@dataclass(frozen=True, slots=True)
class FlashcardRequest:
    institution_id: str
    topic: str
    count: int = 5
    difficulty: Difficulty = Difficulty.MEDIUM
    language: Language = Language.EN


@dataclass(frozen=True, slots=True)
class FlashcardArtifact:
    topic: str
    institution_id: str
    language: Language
    difficulty: Difficulty
    flashcards: list[Flashcard]
    requested_count: int
    generated_count: int
    rejected_count: int
    grounding_score: float
    version: str
    provider: str = ""
    model: str = ""
    prompt_version: str = ""
    refused: bool = False
    reason: str | None = None


# --- Phase 18 Practice Engine domain classes ---

@dataclass(frozen=True, slots=True)
class PracticeQuestion:
    id: str
    type: QuestionType
    prompt: str
    correct_answer: str
    explanation: str
    citations: list[Citation]
    metadata: LearningMetadata
    options: list[QuizOption] | None = None  # required for multiple_choice
    code_template: str | None = None  # required for coding questions
    test_cases: str | None = None  # required for coding questions


@dataclass(frozen=True, slots=True)
class PracticeRequest:
    institution_id: str
    topic: str
    bloom: BloomLevel
    count: int = 5
    question_types: tuple[QuestionType, ...] = (QuestionType.SHORT_ANSWER,)
    language: Language = Language.EN


@dataclass(frozen=True, slots=True)
class PracticeArtifact:
    topic: str
    institution_id: str
    language: Language
    bloom: BloomLevel
    questions: list[PracticeQuestion]
    requested_count: int
    generated_count: int
    rejected_count: int
    grounding_score: float
    version: str
    provider: str = ""
    model: str = ""
    prompt_version: str = ""
    refused: bool = False
    reason: str | None = None
