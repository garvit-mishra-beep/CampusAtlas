"""AssemblyRepository — governed chunk-graph access for assembly (brief §15).

Data access only, no assembly logic. It is the single seam through which
Context Assembly reads chunks that were NOT retrieved (parents, children) — and
every read is governance-filtered through the same governed query retrieval uses
(`build_governed_select`), so expansion can never pull in a superseded, wrong-
institution, or not-yet-effective chunk (rule #5). It also re-validates the
retrieved candidates against live state (`load_governed`).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.repositories.retrieval import RetrievalRepository, build_governed_select
from app.retrieval.types import RetrievalFilterSpec


class AssemblyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._retrieval = RetrievalRepository(session)

    async def load_governed(
        self, chunk_ids: list[uuid.UUID], spec: RetrievalFilterSpec
    ) -> dict[uuid.UUID, Chunk]:
        """Of `chunk_ids`, those that still pass governance now, loaded."""
        return await self._retrieval.load_governed(chunk_ids, spec)

    async def load_children(
        self, parent_ids: list[uuid.UUID], spec: RetrievalFilterSpec
    ) -> dict[uuid.UUID, list[Chunk]]:
        """Governed child chunks, grouped by their `parent_chunk_id`."""
        if not parent_ids:
            return {}
        stmt = (
            build_governed_select(spec)
            .where(Chunk.parent_chunk_id.in_(parent_ids))
            .order_by(Chunk.chunk_index)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        grouped: dict[uuid.UUID, list[Chunk]] = {pid: [] for pid in parent_ids}
        for chunk in rows:
            if chunk.parent_chunk_id is not None:
                grouped.setdefault(chunk.parent_chunk_id, []).append(chunk)
        return grouped

    async def load_by_ids(
        self, chunk_ids: list[uuid.UUID], spec: RetrievalFilterSpec
    ) -> dict[uuid.UUID, Chunk]:
        """Governed load of arbitrary chunk ids (used to fetch parent chunks)."""
        if not chunk_ids:
            return {}
        stmt = build_governed_select(spec).where(Chunk.id.in_(chunk_ids))
        rows = (await self._session.execute(stmt)).scalars().all()
        return {chunk.id: chunk for chunk in rows}

    async def load_parent_ids(self, chunk_ids: list[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID]:
        """Map each chunk id to its `parent_chunk_id` (ungoverned lookup of the
        edge only; the parent chunk itself is loaded governed via `load_by_ids`)."""
        if not chunk_ids:
            return {}
        stmt = select(Chunk.id, Chunk.parent_chunk_id).where(Chunk.id.in_(chunk_ids))
        rows = (await self._session.execute(stmt)).all()
        return {row[0]: row[1] for row in rows if row[1] is not None}
