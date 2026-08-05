"""upload pipeline: processing_status, file_size, version_deleted audit action

Implements Phase 3A (Document Upload & Storage). `processing_status` is
referenced by docs/05_RAG_PIPELINE.md §1 ("Failure sets a `processing_status`
flag") but was never enumerated in docs/04_DATABASE.md's table — this migration
adds it. `file_size` is likewise undocumented in docs/04 but required to
validate/report upload size without re-querying object storage on every read.
`audit_action` gains `version_deleted` for draft-upload deletion (brief §3, a
capability docs/04 §3.1's forward-only lifecycle never anticipated because it
applies only to versions that never became active).

Reversible.

Revision ID: 0003_upload_pipeline
Revises: 0002_document_governance
Create Date: 2026-01-01 02:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003_upload_pipeline"
down_revision: str | None = "0002_document_governance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

processing_status = postgresql.ENUM(
    "uploaded",
    "queued",
    "processing",
    "completed",
    "failed",
    name="processing_status",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    checkfirst = not context.is_offline_mode()
    processing_status.create(bind, checkfirst=checkfirst)

    # New value on an existing enum type — must run outside the value's own
    # transaction to be usable immediately, but Postgres 16 permits
    # ALTER TYPE ... ADD VALUE inside a transaction block (PG >= 12); the
    # value simply cannot be used to *insert* data in that same transaction,
    # which this migration does not do.
    op.execute("ALTER TYPE audit_action ADD VALUE IF NOT EXISTS 'version_deleted'")

    op.add_column(
        "document_versions",
        sa.Column("file_size", sa.BigInteger(), nullable=False, server_default="0"),
    )
    op.alter_column("document_versions", "file_size", server_default=None)

    op.add_column(
        "document_versions",
        sa.Column(
            "processing_status",
            processing_status,
            nullable=False,
            server_default="uploaded",
        ),
    )
    op.alter_column("document_versions", "processing_status", server_default=None)
    op.create_index(
        "ix_document_versions_processing_status",
        "document_versions",
        ["processing_status"],
    )


def downgrade() -> None:
    op.drop_index("ix_document_versions_processing_status", table_name="document_versions")
    op.drop_column("document_versions", "processing_status")
    op.drop_column("document_versions", "file_size")
    # Postgres cannot drop a single enum value; the type itself is dropped only
    # if nothing depends on it, which is true here after the column drop.
    processing_status.drop(op.get_bind(), checkfirst=not context.is_offline_mode())
    # `version_deleted` intentionally remains on `audit_action` — Postgres has
    # no supported `ALTER TYPE ... DROP VALUE`, and removing it would require
    # rebuilding the type. Leaving an unused enum label is harmless.
