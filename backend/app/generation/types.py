"""Grounded-generation domain types.

Free of any provider SDK. The `GroundedResponse` is the final, validated output:
answer text, resolved citations (from the package, never fabricated), the
grounding and validation reports, and full observability (provider/model/prompt
version/usage/latency).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from app.context.types import Citation, ContextPackage, ContextRequest


class Language(StrEnum):
    EN = "en"
    HI = "hi"
    HINGLISH = "hinglish"


class ResponseMode(StrEnum):
    ANSWER = "answer"  # direct grounded answer
    EXPLAIN = "explain"  # explain-this-rule (brief §5)
    SIMPLIFY = "simplify"  # simplify formal language (brief §6)


class GroundingStatus(StrEnum):
    GROUNDED = "grounded"
    AMBIGUOUS = "ambiguous"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True, slots=True)
class LLMMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass(frozen=True, slots=True)
class LLMCompletion:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model: str = ""
    finish_reason: str = ""


@dataclass(frozen=True, slots=True)
class PromptArtifact:
    """The deterministically built, versioned prompt."""

    version: str
    messages: list[LLMMessage]

    @property
    def system(self) -> str:
        return next((m.content for m in self.messages if m.role == "system"), "")

    @property
    def user(self) -> str:
        return next((m.content for m in self.messages if m.role == "user"), "")


@dataclass(frozen=True, slots=True)
class SentenceGrounding:
    sentence: str
    status: GroundingStatus
    overlap: float
    cited_blocks: list[int]  # 1-based block indices referenced by [n] markers
    reason: str


@dataclass(frozen=True, slots=True)
class GroundingReport:
    sentences: list[SentenceGrounding]
    grounding_score: float  # fraction of factual sentences grounded

    @property
    def unsupported(self) -> int:
        return sum(1 for s in self.sentences if s.status is GroundingStatus.UNSUPPORTED)

    @property
    def ambiguous(self) -> int:
        return sum(1 for s in self.sentences if s.status is GroundingStatus.AMBIGUOUS)

    @property
    def grounded(self) -> int:
        return sum(1 for s in self.sentences if s.status is GroundingStatus.GROUNDED)

    @property
    def passed(self) -> bool:
        """No sentence makes an unsupported factual claim (rule #3, §10)."""
        return self.unsupported == 0


@dataclass(frozen=True, slots=True)
class ValidationReport:
    passed: bool
    citations_present: bool
    grounding_passed: bool
    no_fabricated_citations: bool
    language_valid: bool
    formatting_valid: bool
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class GenerationConfig:
    temperature: float
    top_p: float
    max_output_tokens: int
    timeout_ms: int
    grounding_threshold: float
    max_retries: int


@dataclass(frozen=True, slots=True)
class ChatRequest:
    """A chat request: the context-assembly request plus the desired response
    language and mode. Generation always runs the full pipeline first."""

    context: ContextRequest
    language: Language = Language.EN
    mode: ResponseMode = ResponseMode.ANSWER

    @property
    def query(self) -> str:
        return self.context.query


@dataclass(slots=True)
class GroundedResponse:
    """The final validated response — the engine's only output (rule #8)."""

    query: str
    answer: str
    refused: bool
    language: Language
    mode: ResponseMode
    citations: list[Citation]
    grounding: GroundingReport | None
    validation: ValidationReport | None
    package: ContextPackage
    provider: str = ""
    model: str = ""
    prompt_version: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    generation_ms: int = 0
    ttft_ms: int = 0
    retries: int = 0
    fallback_reason: str | None = None
    diagnostics: dict[str, Any] | None = None

    @property
    def grounding_score(self) -> float:
        return self.grounding.grounding_score if self.grounding else 0.0
