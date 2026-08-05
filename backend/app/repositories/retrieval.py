"""Shared retrieval query construction + governance revalidation (brief §10).

`build_governed_select` is the single place the governance predicate is
    expressed, so every retrieval leg — and the post-fusion revalidation — filters
    identically and in-query (docs/04 §3.2).
"""

from __future__ import annotations

import uuid

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.enums import LifecycleStatus
from app.retrieval.types import RetrievalFilterSpec


def build_governed_select(
    spec: RetrievalFilterSpec,
    *,
    require_dense: bool = False,
    require_sparse: bool = False,
) -> Select[tuple[Chunk]]:
    """A `select(Chunk)` carrying the mandatory governance predicate plus any
    composable metadata filters (brief §5). Governance is never optional.
    """
    from sqlalchemy.orm import aliased

    repl = aliased(DocumentVersion)

    stmt = select(Chunk).join(DocumentVersion, Chunk.document_version_id == DocumentVersion.id)
    stmt = stmt.outerjoin(repl, DocumentVersion.superseded_by == repl.id)

    stmt = stmt.where(
        Chunk.institution_id == spec.institution_id,
        DocumentVersion.effective_date <= spec.as_of,
        (
            (DocumentVersion.lifecycle_status == LifecycleStatus.ACTIVE) |
            (
                (DocumentVersion.lifecycle_status == LifecycleStatus.SUPERSEDED) &
                ((repl.id.is_(None)) | (repl.effective_date > spec.as_of))
            ) |
            (
                (DocumentVersion.lifecycle_status == LifecycleStatus.RETIRED) &
                (DocumentVersion.updated_at > spec.as_of)
            )
        )
    )

    if require_dense:
        stmt = stmt.where(Chunk.dense_embedding.is_not(None))
    if require_sparse:
        stmt = stmt.where(Chunk.sparse_embedding.is_not(None))

    md = spec.metadata
    if md.department is not None:
        stmt = stmt.where(Chunk.department == md.department)
    if md.language is not None:
        stmt = stmt.where(Chunk.language == md.language)
    if md.source_priority is not None:
        stmt = stmt.where(Chunk.source_priority == md.source_priority)
    if md.document_type is not None:
        # Document type lives on `documents`, not denormalized onto the chunk.
        stmt = stmt.join(Document, Chunk.document_id == Document.id).where(
            Document.source_type == md.document_type
        )
    return stmt


class RetrievalRepository:
    """Governance revalidation for candidates and cache hits (brief §7, §16)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def load_governed(
        self, chunk_ids: list[uuid.UUID], spec: RetrievalFilterSpec
    ) -> dict[uuid.UUID, Chunk]:
        """Of `chunk_ids`, return only those that STILL pass governance now,
        loaded. A superseded/retired version's chunks disappear here regardless
        of what any cached or snapshotted state claimed.
        """

        if not chunk_ids:
            return {}
        stmt = build_governed_select(spec).where(Chunk.id.in_(chunk_ids))
        rows = (await self._session.execute(stmt)).scalars().all()
        return {chunk.id: chunk for chunk in rows}
