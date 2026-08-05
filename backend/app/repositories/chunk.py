"""Chunk repository — persistence for the corpus (brief §14).

No chunking logic lives here. The one method that carries architectural weight is
`list_active_for_retrieval`: it is the ONLY sanctioned way future retrieval reads
chunks, because it enforces the governance filter as a JOIN on
`document_versions` inside the same query (docs/04 §3.2) rather than trusting the
chunk's own `lifecycle_status_at_ingest` snapshot, which goes stale the moment a
version is superseded.
"""

from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.models.document_version import DocumentVersion
from app.models.enums import LifecycleStatus


class ChunkRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_all(self, chunks: list[Chunk]) -> None:
        self._session.add_all(chunks)
        await self._session.flush()

    async def delete_for_version(self, version_id: uuid.UUID) -> int:
        """Remove a version's chunks. Re-chunking replaces the corpus for that
        version wholesale (chunks are derived data, never edited in place)."""
        result = await self._session.execute(
            delete(Chunk).where(Chunk.document_version_id == version_id)
        )
        await self._session.flush()
        return int(getattr(result, "rowcount", 0) or 0)

    async def list_by_version(self, version_id: uuid.UUID) -> list[Chunk]:
        result = await self._session.execute(
            select(Chunk).where(Chunk.document_version_id == version_id).order_by(Chunk.chunk_index)
        )
        return list(result.scalars().all())

    async def list_page_by_version(
        self, version_id: uuid.UUID, *, limit: int, after_index: int | None = None
    ) -> list[Chunk]:
        """Keyset page over a version's chunks, ordered by `chunk_index`."""
        stmt = select(Chunk).where(Chunk.document_version_id == version_id)
        if after_index is not None:
            stmt = stmt.where(Chunk.chunk_index > after_index)
        result = await self._session.execute(stmt.order_by(Chunk.chunk_index).limit(limit))
        return list(result.scalars().all())

    async def count_for_version(self, version_id: uuid.UUID) -> int:
        result = await self._session.execute(
            select(func.count()).select_from(Chunk).where(Chunk.document_version_id == version_id)
        )
        return int(result.scalar_one())

    async def get_children(self, parent_chunk_id: uuid.UUID) -> list[Chunk]:
        """Child chunks, for context expansion in a later phase (brief §10)."""
        result = await self._session.execute(
            select(Chunk)
            .where(Chunk.parent_chunk_id == parent_chunk_id)
            .order_by(Chunk.chunk_index)
        )
        return list(result.scalars().all())

    async def list_active_for_retrieval(self, *, limit: int = 100) -> list[Chunk]:
        """Chunks belonging to an ACTIVE document version, and nothing else.

        The governance predicate is a join on `document_versions`, evaluated in
        the same query (docs/04 §3.2) — a superseded/draft/retired version's
        chunks are never in the candidate set, regardless of what
        `lifecycle_status_at_ingest` says. Phase 4 adds the vector ordering on
        top of exactly this predicate.
        """
        result = await self._session.execute(
            select(Chunk)
            .join(DocumentVersion, Chunk.document_version_id == DocumentVersion.id)
            .where(DocumentVersion.lifecycle_status == LifecycleStatus.ACTIVE)
            .order_by(Chunk.document_version_id, Chunk.chunk_index)
            .limit(limit)
        )
        return list(result.scalars().all())
