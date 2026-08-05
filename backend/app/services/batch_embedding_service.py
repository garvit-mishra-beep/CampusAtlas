"""BatchEmbeddingService (brief §7, §15, §19) — batching, retries, streaming.

Yields one batch at a time (`AsyncIterator`) rather than returning the whole
corpus, so the caller can persist and commit per batch. That is what makes
indexing memory-efficient, checkpointed, and resumable: an interrupted run leaves
every completed batch durably embedded, and the incremental planner skips them on
the next attempt. There is no separate checkpoint table because the rows *are*
the checkpoint.

A batch that fails with a transient provider error (OOM, device hiccup) is
retried in place; a permanent failure (validation, dimension mismatch)
propagates immediately.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator

from app.core.config import EmbeddingSettings
from app.core.logging import get_logger
from app.embedding import metrics
from app.embedding.errors import EmbeddingGenerationError
from app.models.chunk import Chunk
from app.services.embedding_service import EmbeddedChunk, EmbeddingService

_logger = get_logger(__name__)

# Backoff between retries of a failing batch. Short: a transient device error
# clears quickly, and the worker has its own outer retry budget.
_RETRY_BACKOFF_SECONDS = 0.5


class BatchEmbeddingService:
    def __init__(self, embedding: EmbeddingService, settings: EmbeddingSettings) -> None:
        self._embedding = embedding
        self._settings = settings

    async def stream(
        self, chunks: list[Chunk], *, document_version_id: str, model: str
    ) -> AsyncIterator[list[EmbeddedChunk]]:
        """Embed `chunks` in configurable batches, yielding each completed batch."""

        size = max(1, self._settings.batch_size)
        for batch_index, start in enumerate(range(0, len(chunks), size)):
            batch = chunks[start : start + size]
            _logger.info(
                "embedding batch started",
                extra={
                    "document_version_id": document_version_id,
                    "batch_index": batch_index,
                    "batch_size": len(batch),
                },
            )
            started = time.perf_counter()
            embedded = await self._embed_with_retry(batch, batch_index=batch_index)
            duration_ms = int((time.perf_counter() - started) * 1000)

            metrics.record_batch_metrics(
                document_version_id=document_version_id,
                model=model,
                batch_index=batch_index,
                batch_size=len(batch),
                duration_ms=duration_ms,
                token_total=sum(e.result.token_count for e in embedded),
            )
            _logger.info(
                "embedding batch finished",
                extra={
                    "document_version_id": document_version_id,
                    "batch_index": batch_index,
                    "batch_size": len(batch),
                    "duration_ms": duration_ms,
                },
            )
            yield embedded

    async def _embed_with_retry(
        self, batch: list[Chunk], *, batch_index: int
    ) -> list[EmbeddedChunk]:
        attempts = self._settings.max_retries + 1
        last_error: EmbeddingGenerationError | None = None

        for attempt in range(1, attempts + 1):
            try:
                return await self._embedding.embed(batch)
            except EmbeddingGenerationError as exc:
                last_error = exc
                if attempt == attempts:
                    break
                _logger.warning(
                    "embedding batch failed; retrying",
                    extra={
                        "batch_index": batch_index,
                        "attempt": attempt,
                        "max_attempts": attempts,
                        "reason_code": exc.reason_code,
                    },
                )
                await asyncio.sleep(_RETRY_BACKOFF_SECONDS)

        assert last_error is not None  # noqa: S101 - loop always sets it before break
        raise last_error
