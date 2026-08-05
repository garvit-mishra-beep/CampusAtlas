"""IndexDocumentService — the semantic-indexing orchestrator (brief §1, §10).

    EMBEDDING → plan (skip/reuse/embed) → stream batches → persist+commit each
             → INDEXING → verify → READY_FOR_RETRIEVAL

Each batch is committed as it completes, which makes the run checkpointed and
resumable: an interruption leaves finished batches durably embedded, and the
incremental planner skips them on the next attempt. The rows are the checkpoint.

No retrieval, no search, no fusion (Constraints) — this produces the index.
"""

from __future__ import annotations

import time
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.embedding import metrics
from app.embedding.errors import IndexingError
from app.embedding.provider import EmbeddingProvider
from app.models.enums import ProcessingStatus
from app.repositories.document_version import DocumentVersionRepository
from app.repositories.embedding import EmbeddingRepository
from app.repositories.index import IndexRepository
from app.services.batch_embedding_service import BatchEmbeddingService
from app.services.embedding_service import EmbeddingService
from app.services.incremental_index_service import IncrementalIndexService
from app.services.indexing_service import IndexingService
from app.services.processing_status_service import ProcessingStatusService

_logger = get_logger(__name__)


class IndexDocumentService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        settings: Settings,
        provider: EmbeddingProvider,
    ) -> None:
        self._session = session
        self._settings = settings
        self._provider = provider
        self._versions = DocumentVersionRepository(session)
        self._embeddings = EmbeddingRepository(session)
        self._status = ProcessingStatusService(session)

        embedding = EmbeddingService(provider, settings.embedding)
        self._batches = BatchEmbeddingService(embedding, settings.embedding)
        self._incremental = IncrementalIndexService(self._embeddings)
        self._indexing = IndexingService(self._embeddings, IndexRepository(session))

    async def index_version(self, version_id: uuid.UUID) -> int:
        """Build the semantic index for one version. Returns chunks embedded."""

        version = await self._versions.get_by_id(version_id)
        if version is None:
            raise NotFoundError(f"Document version {version_id} not found.")

        version_ref = str(version_id)
        model, model_version = self._provider.name, self._provider.version

        _logger.info(
            "embedding started",
            extra={"document_version_id": version_ref, "model": model},
        )
        await self._status.mark(version_id, ProcessingStatus.EMBEDDING)
        started = time.perf_counter()

        chunks = await self._embeddings.list_chunks_for_version(version_id)
        if not chunks:
            raise IndexingError(f"Version {version_id} has no chunks to index.")

        plan = await self._incremental.plan(
            chunks, model=model, version=model_version, document_version_id=version_ref
        )

        embedded_count = 0
        token_total = 0
        async for batch in self._batches.stream(
            plan.to_embed, document_version_id=version_ref, model=model
        ):
            await self._indexing.persist_batch(batch, model=model, version=model_version)
            # Commit per batch: this is the checkpoint that makes the run resumable.
            await self._session.commit()
            embedded_count += len(batch)
            token_total += sum(item.result.token_count for item in batch)

        _logger.info(
            "embedding finished",
            extra={"document_version_id": version_ref, "chunks_embedded": embedded_count},
        )

        await self._status.mark(version_id, ProcessingStatus.INDEXING)
        await self._indexing.verify(version_id)
        _logger.info("index updated", extra={"document_version_id": version_ref})

        await self._status.mark(version_id, ProcessingStatus.READY_FOR_RETRIEVAL)

        duration_ms = int((time.perf_counter() - started) * 1000)
        metrics.record_indexing_metrics(
            document_version_id=version_ref,
            model=model,
            model_version=model_version,
            embedded=embedded_count,
            skipped=len(plan.skipped),
            reused=len(plan.reused),
            failures=0,
            batch_size=self._settings.embedding.batch_size,
            duration_ms=duration_ms,
            token_total=token_total,
            success=True,
        )
        _logger.info(
            "semantic indexing completed",
            extra={
                "document_version_id": version_ref,
                "chunks_embedded": embedded_count,
                "chunks_skipped": len(plan.skipped),
                "chunks_reused": len(plan.reused),
                "duration_ms": duration_ms,
            },
        )
        return embedded_count

    async def mark_failed(self, version_id: uuid.UUID, error: Exception) -> None:
        """Record a permanent (or retries-exhausted) indexing failure."""

        reason_code = getattr(error, "reason_code", "indexing_error")
        message = getattr(error, "message", str(error))
        await self._status.mark(
            version_id, ProcessingStatus.FAILED, error=f"{reason_code}: {message}"
        )
        metrics.record_indexing_metrics(
            document_version_id=str(version_id),
            model=self._provider.name,
            model_version=self._provider.version,
            embedded=0,
            skipped=0,
            reused=0,
            failures=1,
            batch_size=self._settings.embedding.batch_size,
            duration_ms=0,
            token_total=0,
            success=False,
            reason_code=reason_code,
        )
        _logger.warning(
            "semantic indexing failed",
            extra={"document_version_id": str(version_id), "reason_code": reason_code},
        )
