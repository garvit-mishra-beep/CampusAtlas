"""Chunk model — one retrieval unit of the corpus (docs/04 §1.3, extended).

Implements docs/04's `chunks` table minus the vector columns
(`dense_embedding`/`sparse_embedding`), which arrive with BGE-M3 in Phase 4, and
plus the rich governance/citation metadata Phase 3C's brief §4 requires.

## Governance warning

`lifecycle_status_at_ingest` is a SNAPSHOT taken when the chunk was created. It
is for audit/debug only. Lifecycle is mutable — a version becomes `superseded`
long after its chunks were written — so filtering retrieval on this column would
serve superseded content, the exact failure PRD §5 forbids. Governance filtering
MUST join `document_versions` in the same query (docs/04 §3.2); see
`ChunkRepository.list_active_for_retrieval`.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON as SA_JSON
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import get_settings
from app.db.base import Base
from app.db.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin
from app.db.types import DenseVector, SparseVector, TSVector
from app.models.enums import ChunkType, LifecycleStatus

# Dimensions are fixed at import time from configuration (ADR-006): the schema
# commits to them, and changing them is an Alembic migration + full re-index.
_EMBEDDING = get_settings().embedding

if TYPE_CHECKING:
    from app.models.document import Document
    from app.models.document_version import DocumentVersion

_JSON_TYPE = SA_JSON().with_variant(JSONB(), "postgresql")


class Chunk(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "chunks"
    __table_args__ = (
        # Chunks are regenerated wholesale, so order is stable per version.
        UniqueConstraint("document_version_id", "chunk_index", name="chunk_version_index"),
        # Deduplication is enforced at the schema level, not just in the validator.
        UniqueConstraint("document_version_id", "content_hash", name="chunk_version_content"),
        CheckConstraint("char_count > 0", name="chunk_char_count_positive"),
        CheckConstraint("token_estimate > 0", name="chunk_token_estimate_positive"),
        CheckConstraint("end_element >= start_element", name="chunk_element_span_valid"),
        Index("ix_chunks_document_version_type", "document_version_id", "chunk_type"),
        # Incremental indexing reuses an existing embedding when another chunk
        # already embedded the exact same text under the same model+version
        # (brief §8). The key is the embedding checksum, not `content_hash`:
        # the embedded text includes the heading path, so two chunks with equal
        # content but different hierarchy are NOT interchangeable.
        Index(
            "ix_chunks_embedding_reuse",
            "embedding_checksum",
            "embedding_model",
            "embedding_version",
        ),
    )

    # --- identity / lineage ---
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    # Parent–child expansion (brief §10): chapter → section → clause → exception.
    parent_chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chunks.id", ondelete="SET NULL"), nullable=True
    )

    # --- hierarchy (brief §3) ---
    section_path: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    section_heading: Mapped[str | None] = mapped_column(String(512), nullable=True)
    parent_section: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Full ancestor heading chain, outermost first.
    heading_path: Mapped[list[str]] = mapped_column(_JSON_TYPE, nullable=False, default=list)

    # --- content ---
    chunk_type: Mapped[ChunkType] = mapped_column(
        Enum(ChunkType, name="chunk_type", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        index=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Structural payload for tables/lists so their shape survives persistence
    # (brief §6, §7 — "do not flatten"). Null for prose chunks.
    structured_content: Mapped[dict[str, Any] | None] = mapped_column(_JSON_TYPE, nullable=True)

    # --- citation integrity (brief §11) ---
    start_element: Mapped[int] = mapped_column(Integer, nullable=False)
    end_element: Mapped[int] = mapped_column(Integer, nullable=False)
    # A chunk can span pages, so a single `page_number` (docs/04) is insufficient.
    page_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Section paths this chunk explicitly references (docs/04 `references_section`).
    references_section: Mapped[list[str]] = mapped_column(_JSON_TYPE, nullable=False, default=list)

    # --- inherited governance metadata (brief §12) ---
    institution_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    department: Mapped[str | None] = mapped_column(String(255), nullable=True)
    language: Mapped[str] = mapped_column(String(8), nullable=False)
    source_priority: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # SNAPSHOT ONLY — never filter retrieval on this. See module docstring.
    lifecycle_status_at_ingest: Mapped[LifecycleStatus] = mapped_column(
        Enum(
            LifecycleStatus,
            name="lifecycle_status",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )

    # --- size / integrity ---
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)
    token_estimate: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    # --- semantic index (Phase 4) -------------------------------------------
    # All three representations describe the SAME chunk revision. They are
    # written in one transaction and cleared together; `search_vector` is
    # database-generated, so it cannot drift from `content` (brief §9).
    dense_embedding: Mapped[list[float] | None] = mapped_column(
        DenseVector(_EMBEDDING.dense_dim), nullable=True
    )
    sparse_embedding: Mapped[dict[int, float] | None] = mapped_column(
        SparseVector(_EMBEDDING.sparse_dim), nullable=True
    )
    # GENERATED ALWAYS ... STORED on Postgres (migration 0006). Never written by
    # the ORM — declared here only so queries and reflection see it.
    search_vector: Mapped[str | None] = mapped_column(TSVector(), nullable=True)

    # --- embedding provenance (brief §4, §6) ---
    embedding_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    embedding_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    embedded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Real tokenizer count from the provider (vs `token_estimate`, the Phase 3C
    # heuristic used only to size chunks).
    token_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # SHA-256 of the exact text that was embedded (`contextualized_text()`), NOT
    # of the vector. This is the incremental-indexing key: if it matches, and the
    # model+version match, the chunk is already correctly indexed (ADR-006).
    embedding_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)

    document: Mapped[Document] = relationship(lazy="raise")
    version: Mapped[DocumentVersion] = relationship(lazy="raise")

    @property
    def is_embedded(self) -> bool:
        return self.embedded_at is not None and self.dense_embedding is not None
