"""Embedding repository — persistence for chunk embeddings (brief §14).

No embedding logic, no batching, no validation. The one method with
architectural weight is `find_reusable`, which answers "has this exact text
already been embedded by this model+version?" — the query that makes Phase 3C's
delete-and-recreate chunking cheap instead of a full re-embed.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.embedding.provider import EmbeddingResult
from app.models.chunk import Chunk


class EmbeddingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_chunks_for_version(self, version_id: uuid.UUID) -> list[Chunk]:
        result = await self._session.execute(
            select(Chunk).where(Chunk.document_version_id == version_id).order_by(Chunk.chunk_index)
        )
        return list(result.scalars().all())

    async def find_reusable(self, *, checksum: str, model: str, version: str) -> Chunk | None:
        """An already-embedded chunk whose embedded text hashes identically.

        Matching on the embedding checksum (not `content_hash`) is deliberate:
        the embedded text carries the heading path, so two chunks with the same
        body but different hierarchy embed differently and must not share vectors.
        """
        result = await self._session.execute(
            select(Chunk)
            .where(
                Chunk.embedding_checksum == checksum,
                Chunk.embedding_model == model,
                Chunk.embedding_version == version,
                Chunk.embedded_at.is_not(None),
            )
            .limit(1)
        )
        return result.scalars().first()

    def apply_embedding(
        self,
        chunk: Chunk,
        result: EmbeddingResult,
        *,
        model: str,
        version: str,
        checksum: str,
    ) -> None:
        """Write all representations of one chunk together. Callers commit per
        batch, so a chunk is never left half-indexed (brief §9)."""
        chunk.dense_embedding = result.dense
        chunk.sparse_embedding = result.sparse
        chunk.token_count = result.token_count
        chunk.embedding_model = model
        chunk.embedding_version = version
        chunk.embedding_checksum = checksum
        chunk.embedded_at = datetime.now(UTC)

    def copy_embedding(self, target: Chunk, donor: Chunk) -> None:
        """Reuse a donor's vectors for an identical embedded text (brief §8)."""
        target.dense_embedding = donor.dense_embedding
        target.sparse_embedding = donor.sparse_embedding
        target.token_count = donor.token_count
        target.embedding_model = donor.embedding_model
        target.embedding_version = donor.embedding_version
        target.embedding_checksum = donor.embedding_checksum
        target.embedded_at = datetime.now(UTC)

    async def flush(self) -> None:
        await self._session.flush()

    async def count_embedded(self, version_id: uuid.UUID) -> int:
        result = await self._session.execute(
            select(func.count())
            .select_from(Chunk)
            .where(
                Chunk.document_version_id == version_id,
                Chunk.embedded_at.is_not(None),
            )
        )
        return int(result.scalar_one())

    async def count_pending(self, version_id: uuid.UUID) -> int:
        result = await self._session.execute(
            select(func.count())
            .select_from(Chunk)
            .where(
                Chunk.document_version_id == version_id,
                Chunk.embedded_at.is_(None),
            )
        )
        return int(result.scalar_one())
