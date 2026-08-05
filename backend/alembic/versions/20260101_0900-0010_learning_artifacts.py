"""learning artifact registry tables

Revision ID: 0010_learning_artifacts
Revises: 0009_phase12_extensions
Create Date: 2026-01-01 09:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010_learning_artifacts"
down_revision: str | None = "0009_phase12_extensions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "learning_artifacts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("logical_key", sa.String(length=256), nullable=False),
        sa.Column("artifact_type", sa.String(length=32), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("corpus_version", sa.String(length=64), nullable=False),
        sa.Column("prompt_version", sa.String(length=64), nullable=False),
        sa.Column("generator_version", sa.String(length=64), nullable=False),
        sa.Column("evaluation_version", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("grounding_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("citation_coverage", sa.Float(), nullable=False, server_default="0"),
        sa.Column("difficulty", sa.String(length=32), nullable=True),
        sa.Column("bloom", sa.String(length=32), nullable=True),
        sa.Column("course", sa.String(length=128), nullable=True),
        sa.Column("subject", sa.String(length=128), nullable=True),
        sa.Column("unit", sa.String(length=128), nullable=True),
        sa.Column("topic", sa.String(length=256), nullable=True),
        sa.Column("concept", sa.String(length=256), nullable=True),
        sa.Column("source_chunk_ids", _JSON, nullable=False),
        sa.Column("source_document_version_ids", _JSON, nullable=False),
        sa.Column("citation_ids", _JSON, nullable=False),
        sa.Column("payload", _JSON, nullable=False),
        sa.Column("generation_metadata", _JSON, nullable=True),
        sa.Column("learning_metadata", _JSON, nullable=True),
        sa.Column("observability_metadata", _JSON, nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
        sa.Column("lifecycle_state", sa.String(length=24), nullable=False, server_default="draft"),
        sa.Column("evaluation_id", sa.String(length=64), nullable=True),
        sa.Column("evaluation_result", _JSON, nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("logical_key", "version", name="uq_learning_artifact_logical_version"),
    )
    op.create_index("ix_learning_artifacts_logical_key", "learning_artifacts", ["logical_key"])
    op.create_index("ix_learning_artifacts_artifact_type", "learning_artifacts", ["artifact_type"])
    op.create_index("ix_learning_artifacts_version", "learning_artifacts", ["version"])
    op.create_index("ix_learning_artifacts_content_hash", "learning_artifacts", ["content_hash"])
    op.create_index(
        "ix_learning_artifacts_institution_id", "learning_artifacts", ["institution_id"]
    )
    op.create_index("ix_learning_artifacts_difficulty", "learning_artifacts", ["difficulty"])
    op.create_index("ix_learning_artifacts_bloom", "learning_artifacts", ["bloom"])
    op.create_index("ix_learning_artifacts_course", "learning_artifacts", ["course"])
    op.create_index("ix_learning_artifacts_topic", "learning_artifacts", ["topic"])
    op.create_index("ix_learning_artifacts_status", "learning_artifacts", ["status"])
    op.create_index(
        "ix_learning_artifacts_lifecycle_state", "learning_artifacts", ["lifecycle_state"]
    )

    op.create_table(
        "learning_artifact_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "artifact_id",
            sa.Uuid(),
            sa.ForeignKey("learning_artifacts.id"),
            nullable=False,
        ),
        sa.Column("from_state", sa.String(length=24), nullable=True),
        sa.Column("to_state", sa.String(length=24), nullable=False),
        sa.Column("action", sa.String(length=48), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_learning_artifact_events_artifact_id", "learning_artifact_events", ["artifact_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_learning_artifact_events_artifact_id", table_name="learning_artifact_events")
    op.drop_table("learning_artifact_events")
    for name in (
        "ix_learning_artifacts_lifecycle_state",
        "ix_learning_artifacts_status",
        "ix_learning_artifacts_topic",
        "ix_learning_artifacts_course",
        "ix_learning_artifacts_bloom",
        "ix_learning_artifacts_difficulty",
        "ix_learning_artifacts_institution_id",
        "ix_learning_artifacts_content_hash",
        "ix_learning_artifacts_version",
        "ix_learning_artifacts_artifact_type",
        "ix_learning_artifacts_logical_key",
    ):
        op.drop_index(name, table_name="learning_artifacts")
    op.drop_table("learning_artifacts")
