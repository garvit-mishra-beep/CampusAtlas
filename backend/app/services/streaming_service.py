"""StreamingService — citation-safe streaming (brief §12).

Streaming that never reveals unsupported intermediate content: tokens are
buffered into complete sentences, and each sentence is grounding-validated
*before* it is emitted. An unsupported sentence aborts the stream to the fixed
refusal — the user never sees an ungrounded claim. Provider errors during the
stream degrade to the refusal too (brief §19).
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator

from app.context.types import ContextPackage
from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.errors import (
    GenerationTimeoutError,
    MalformedResponseError,
    ProviderUnavailableError,
    RateLimitError,
)
from app.generation.grounding import ground_response
from app.generation.provider import LLMProvider
from app.generation.types import GenerationConfig, Language, LLMMessage

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_STREAM_ERRORS = (
    ProviderUnavailableError,
    GenerationTimeoutError,
    RateLimitError,
    MalformedResponseError,
)


def _extract_sentences(buffer: str) -> tuple[list[str], str]:
    parts = _SENTENCE_SPLIT.split(buffer)
    if len(parts) <= 1:
        return [], buffer
    return parts[:-1], parts[-1]


class StreamingService:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    async def stream(
        self,
        *,
        messages: list[LLMMessage],
        package: ContextPackage,
        language: Language,
        config: GenerationConfig,
    ) -> AsyncIterator[str]:
        buffer = ""
        try:
            async for delta in self._provider.stream(messages, config):
                buffer += delta
                complete, buffer = _extract_sentences(buffer)
                for sentence in complete:
                    if self._unsupported(sentence, package, language, config):
                        yield NOT_FOUND_RESPONSE
                        return
                    yield sentence + " "
            tail = buffer.strip()
            if tail:
                if self._unsupported(tail, package, language, config):
                    yield NOT_FOUND_RESPONSE
                    return
                yield tail
        except _STREAM_ERRORS:
            yield NOT_FOUND_RESPONSE

    def _unsupported(
        self, sentence: str, package: ContextPackage, language: Language, config: GenerationConfig
    ) -> bool:
        report = ground_response(
            sentence, package, language=language, threshold=config.grounding_threshold
        )
        return not report.passed
