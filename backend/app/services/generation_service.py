"""GenerationService — the single call into the LLM provider (brief §4, §15).

Delegates to the injected `LLMProvider` and returns its completion. All grounding,
citation, and validation happen *after* this, in dedicated services — this one's
sole responsibility is producing a raw completion. Errors are already normalized
by the provider into `app.generation.errors`.
"""

from __future__ import annotations

from app.generation.provider import LLMProvider
from app.generation.types import GenerationConfig, LLMCompletion, LLMMessage


class GenerationService:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    @property
    def provider_name(self) -> str:
        return self._provider.name

    @property
    def model(self) -> str:
        return self._provider.model

    async def generate(self, messages: list[LLMMessage], config: GenerationConfig) -> LLMCompletion:
        return await self._provider.generate(messages, config)
