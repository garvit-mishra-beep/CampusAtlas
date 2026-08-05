"""evaluation runs: persisted, versioned, immutable evaluation records

Phase 9 (AI Evaluation Platform): adds the `evaluation_runs` table storing each
evaluation's headline gate metrics, the full machine-readable report (JSON/JSONB),
and a content hash. Append-only by design (no update path) so stored metrics are
tamper-evident (brief §23). Powers history, report-by-id, and regression baselines.

Reversible.

Revision ID: 0007_evaluation_runs
Revises: 0006_semantic_index
Create Date: 2026-01-01 06:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_evaluation_runs"
down_revision: str | None = "0006_semantic_index"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "evaluation_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("dataset_name", sa.String(length=255), nullable=False),
        sa.Column("dataset_version", sa.String(length=64), nullable=False),
        sa.Column("dataset_checksum", sa.String(length=64), nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("build_label", sa.String(length=255), nullable=False),
        sa.Column("case_count", sa.Integer(), nullable=False),
        sa.Column("governance_accuracy", sa.Float(), nullable=False),
        sa.Column("hallucination_rate", sa.Float(), nullable=False),
        sa.Column("citation_accuracy", sa.Float(), nullable=False),
        sa.Column("explainability_coverage", sa.Float(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("report", _JSON_TYPE, nullable=False),
        sa.Column("report_hash", sa.String(length=64), nullable=False),
    )
    op.create_index("ix_evaluation_runs_build_label", "evaluation_runs", ["build_label"])
    op.create_index("ix_evaluation_runs_passed", "evaluation_runs", ["passed"])


def downgrade() -> None:
    op.drop_index("ix_evaluation_runs_passed", table_name="evaluation_runs")
    op.drop_index("ix_evaluation_runs_build_label", table_name="evaluation_runs")
    op.drop_table("evaluation_runs")
