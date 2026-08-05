"""document intelligence: parsing statuses, processing_error, document_structures

Phase 3B (Document Intelligence — Parsing & Normalization):
  * expands `processing_status` with the parsing pipeline states (brief §15):
    parsing, normalizing, parsed;
  * adds `document_versions.processing_error` for the persisted failure reason
    (brief §16);
  * creates `document_structures`, the 1:1 store of the normalized parse result,
    kept separate from the raw file in object storage (brief §17).

Reversible. Enum values cannot be dropped by Postgres, so the new
`processing_status` labels remain on downgrade (harmless; see migration 0003).

Revision ID: 0004_document_structures
Revises: 0003_upload_pipeline
Create Date: 2026-01-01 03:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0004_document_structures"
down_revision: str | None = "0003_upload_pipeline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # New parsing-pipeline states on the existing enum (brief §15).
    for value in ("parsing", "normalizing", "parsed"):
        op.execute(f"ALTER TYPE processing_status ADD VALUE IF NOT EXISTS '{value}'")

    op.add_column(
        "document_versions",
        sa.Column("processing_error", sa.Text(), nullable=True),
    )

    op.create_table(
        "document_structures",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("parser_name", sa.String(length=64), nullable=False),
        sa.Column("parser_version", sa.String(length=64), nullable=False),
        sa.Column("ocr_used", sa.Boolean(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("section_count", sa.Integer(), nullable=False),
        sa.Column("table_count", sa.Integer(), nullable=False),
        sa.Column("heading_count", sa.Integer(), nullable=False),
        sa.Column("paragraph_count", sa.Integer(), nullable=False),
        sa.Column("parse_duration_ms", sa.Integer(), nullable=True),
        sa.Column("normalize_duration_ms", sa.Integer(), nullable=True),
        sa.Column("document_metadata", postgresql.JSONB(), nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_document_structures"),
        sa.ForeignKeyConstraint(
            ["document_version_id"],
            ["document_versions.id"],
            name="fk_document_structures_document_version_id_document_versions",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "document_version_id", name="uq_document_structures_document_version_id"
        ),
    )
    op.create_index(
        "ix_document_structures_document_version_id",
        "document_structures",
        ["document_version_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_document_structures_document_version_id", table_name="document_structures")
    op.drop_table("document_structures")
    op.drop_column("document_versions", "processing_error")
    # `parsing` / `normalizing` / `parsed` remain on the processing_status enum —
    # Postgres has no supported DROP VALUE (see migration 0003's note).
