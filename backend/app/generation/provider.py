"""The LLM provider abstraction — business logic depends on THIS (brief §7).

`LLMProvider` is the seam that keeps every concrete backend (OpenAI, Ollama,
vLLM, OpenRouter, …) out of the service layer. The `ChatService`, generation,
grounding, and streaming services are typed against this interface; swapping a
model or backend is a config change plus (at most) a new adapter — never a change
to grounding or validation logic (rule #7).

A provider takes chat messages + a `GenerationConfig` and returns a completion,
or streams text deltas. It normalizes every backend failure into
`app.generation.errors` so callers classify uniformly and degrade to the refusal.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from app.generation.types import GenerationConfig, LLMCompletion, LLMMessage


class LLMProvider(ABC):
    """Produces grounded completions from a prompt. Stateless, replaceable."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier (e.g. "openai", "ollama")."""

    @property
    @abstractmethod
    def model(self) -> str:
        """Model identifier being served."""

    @abstractmethod
    async def generate(self, messages: list[LLMMessage], config: GenerationConfig) -> LLMCompletion:
        """Return one completion. Raises an `app.generation.errors` type on failure."""

    @abstractmethod
    def stream(self, messages: list[LLMMessage], config: GenerationConfig) -> AsyncIterator[str]:
        """Yield text deltas as they arrive. Raises an `app.generation.errors`
        type on failure."""

    @abstractmethod
    async def health_check(self) -> bool:
        """True iff the provider is reachable. Never raises."""
