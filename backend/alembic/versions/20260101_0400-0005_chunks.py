"""corpus engineering: chunks table + chunking processing statuses

Phase 3C (Corpus Engineering & Structural Chunking):
  * expands `processing_status` with `chunking` and `ready_for_embedding`
    (brief §16 — READY_FOR_EMBEDDING is ingestion's terminal success state);
  * creates the `chunks` table from docs/04 §1.3, WITHOUT the
    `dense_embedding`/`sparse_embedding` columns (Phase 4, with BGE-M3), and
    with the rich citation/governance metadata brief §4 requires.

`lifecycle_status_at_ingest` reuses the existing `lifecycle_status` enum type
(created in migration 0002) — it is a snapshot for audit only; retrieval filters
by joining `document_versions` (docs/04 §3.2).

Reversible. Enum values cannot be dropped by Postgres, so the new
`processing_status` labels remain on downgrade (see migration 0003's note).

Revision ID: 0005_chunks
Revises: 0004_document_structures
Create Date: 2026-01-01 04:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0005_chunks"
down_revision: str | None = "0004_document_structures"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

chunk_type = postgresql.ENUM(
    "paragraph",
    "heading",
    "table",
    "list",
    "notice",
    "definition",
    "rule",
    "exception",
    "appendix",
    name="chunk_type",
    create_type=False,
)
# Already exists (migration 0002) — referenced, never re-created.
lifecycle_status = postgresql.ENUM(
    "draft", "active", "superseded", "retired", name="lifecycle_status", create_type=False
)


def upgrade() -> None:
    for value in ("chunking", "ready_for_embedding"):
        op.execute(f"ALTER TYPE processing_status ADD VALUE IF NOT EXISTS '{value}'")

    bind = op.get_bind()
    chunk_type.create(bind, checkfirst=not context.is_offline_mode())

    op.create_table(
        "chunks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("parent_chunk_id", sa.Uuid(), nullable=True),
        sa.Column("section_path", sa.String(length=255), nullable=False),
        sa.Column("section_heading", sa.String(length=512), nullable=True),
        sa.Column("parent_section", sa.String(length=255), nullable=True),
        sa.Column("heading_path", postgresql.JSONB(), nullable=False),
        sa.Column("chunk_type", chunk_type, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("structured_content", postgresql.JSONB(), nullable=True),
        sa.Column("start_element", sa.Integer(), nullable=False),
        sa.Column("end_element", sa.Integer(), nullable=False),
        sa.Column("page_start", sa.Integer(), nullable=True),
        sa.Column("page_end", sa.Integer(), nullable=True),
        sa.Column("references_section", postgresql.JSONB(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("department", sa.String(length=255), nullable=True),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("source_priority", sa.Integer(), nullable=False),
        sa.Column("effective_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lifecycle_status_at_ingest", lifecycle_status, nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False),
        sa.Column("token_estimate", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_chunks"),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_chunks_document_id_documents",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_version_id"],
            ["document_versions.id"],
            name="fk_chunks_document_version_id_document_versions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["parent_chunk_id"],
            ["chunks.id"],
            name="fk_chunks_parent_chunk_id_chunks",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint("document_version_id", "chunk_index", name="chunk_version_index"),
        sa.UniqueConstraint("document_version_id", "content_hash", name="chunk_version_content"),
        sa.CheckConstraint("char_count > 0", name="ck_chunks_chunk_char_count_positive"),
        sa.CheckConstraint("token_estimate > 0", name="ck_chunks_chunk_token_estimate_positive"),
        sa.CheckConstraint(
            "end_element >= start_element", name="ck_chunks_chunk_element_span_valid"
        ),
    )
    op.create_index("ix_chunks_document_id", "chunks", ["document_id"])
    op.create_index("ix_chunks_document_version_id", "chunks", ["document_version_id"])
    op.create_index("ix_chunks_section_path", "chunks", ["section_path"])
    op.create_index("ix_chunks_chunk_type", "chunks", ["chunk_type"])
    op.create_index("ix_chunks_institution_id", "chunks", ["institution_id"])
    op.create_index("ix_chunks_content_hash", "chunks", ["content_hash"])
    op.create_index(
        "ix_chunks_document_version_type", "chunks", ["document_version_id", "chunk_type"]
    )


def downgrade() -> None:
    for name in (
        "ix_chunks_document_version_type",
        "ix_chunks_content_hash",
        "ix_chunks_institution_id",
        "ix_chunks_chunk_type",
        "ix_chunks_section_path",
        "ix_chunks_document_version_id",
        "ix_chunks_document_id",
    ):
        op.drop_index(name, table_name="chunks")
    op.drop_table("chunks")
    chunk_type.drop(op.get_bind(), checkfirst=not context.is_offline_mode())
    # `chunking` / `ready_for_embedding` remain on processing_status — Postgres
    # has no supported ALTER TYPE ... DROP VALUE (see migration 0003's note).
