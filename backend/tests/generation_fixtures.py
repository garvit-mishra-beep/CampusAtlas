"""Deterministic fake LLM provider + helpers for Phase 8 tests.

The whole generation pipeline (prompt, grounding, citation, validation, streaming,
chat, API) must be testable without a real LLM or network. `FakeLLMProvider`
produces deterministic completions derived from the evidence in the prompt, so a
"grounded" answer really does overlap the evidence and cite it.

Modes:
* ``grounded``            — echoes evidence block [1] verbatim + a `[1]` citation.
* ``refuse``              — returns the exact refusal string.
* ``ungrounded``          — invents a figure not in the evidence (fails grounding).
* ``fabricated_citation`` — cites a non-existent block [99].
`fail_first` returns ``ungrounded`` for the first N calls then ``grounded`` (retry).
`error` makes every call raise a provider error.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.provider import LLMProvider
from app.generation.types import GenerationConfig, LLMCompletion, LLMMessage


def _first_block_text(messages: list[LLMMessage]) -> str:
    user = next((m.content for m in messages if m.role == "user"), "")
    marker = "<<<EVIDENCE\n"
    start = user.find(marker)
    if start < 0:
        return ""
    body = user[start + len(marker) :].rsplit("\nEVIDENCE", 1)[0].strip()
    first = body.split("\n\n")[0]
    lines = first.split("\n")
    return "\n".join(lines[1:]).strip() if len(lines) > 1 else first


def _chunks(text: str, parts: int = 3) -> list[str]:
    size = max(1, len(text) // parts)
    return [text[i : i + size] for i in range(0, len(text), size)] or [text]


class FakeLLMProvider(LLMProvider):
    def __init__(
        self,
        *,
        mode: str = "grounded",
        error: Exception | None = None,
        fail_first: int = 0,
        model: str = "fake-llm",
        provider: str = "fake",
    ) -> None:
        self._mode = mode
        self._error = error
        self._fail_first = fail_first
        self._model = model
        self._provider = provider
        self.calls = 0

    @property
    def name(self) -> str:
        return self._provider

    @property
    def model(self) -> str:
        return self._model

    async def generate(self, messages: list[LLMMessage], config: GenerationConfig) -> LLMCompletion:
        self.calls += 1
        if self._error is not None:
            raise self._error
        return LLMCompletion(
            text=self._text(messages),
            prompt_tokens=42,
            completion_tokens=17,
            model=self._model,
            finish_reason="stop",
        )

    async def stream(
        self, messages: list[LLMMessage], config: GenerationConfig
    ) -> AsyncIterator[str]:
        self.calls += 1
        if self._error is not None:
            raise self._error
        for chunk in _chunks(self._text(messages)):
            yield chunk

    async def health_check(self) -> bool:
        return self._error is None

    def _text(self, messages: list[LLMMessage]) -> str:
        if self._mode == "refuse":
            return NOT_FOUND_RESPONSE
        block = _first_block_text(messages) or "the university policy applies"
        if self._fail_first and self.calls <= self._fail_first:
            return "The special exemption fee is 91827 rupees [1]."
        if self._mode == "ungrounded":
            return "The special exemption fee is 91827 rupees [1]."
        if self._mode == "fabricated_citation":
            return f"{block} [99]."
        return f"{block} [1]."
