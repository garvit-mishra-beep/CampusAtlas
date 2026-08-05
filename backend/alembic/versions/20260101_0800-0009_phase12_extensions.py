"""phase12 extensions tables and columns

Revision ID: 0009_phase12_extensions
Revises: 0008_admin_platform
Create Date: 2026-01-01 08:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_phase12_extensions"
down_revision: str | None = "0008_admin_platform"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
_DEFAULT_TENANT = "11111111-1111-1111-1111-111111111111"


def upgrade() -> None:
    # 1. Add institution_id to existing tables
    op.add_column(
        "users",
        sa.Column(
            "institution_id",
            sa.Uuid(),
            nullable=False,
            server_default=_DEFAULT_TENANT,
        ),
    )
    op.create_index("ix_users_institution_id", "users", ["institution_id"])

    op.add_column(
        "prompt_versions",
        sa.Column(
            "institution_id",
            sa.Uuid(),
            nullable=False,
            server_default=_DEFAULT_TENANT,
        ),
    )
    op.create_index("ix_prompt_versions_institution_id", "prompt_versions", ["institution_id"])

    op.add_column(
        "dictionary_versions",
        sa.Column(
            "institution_id",
            sa.Uuid(),
            nullable=False,
            server_default=_DEFAULT_TENANT,
        ),
    )
    op.create_index(
        "ix_dictionary_versions_institution_id",
        "dictionary_versions",
        ["institution_id"],
    )

    op.add_column(
        "scheduled_tasks",
        sa.Column(
            "institution_id",
            sa.Uuid(),
            nullable=False,
            server_default=_DEFAULT_TENANT,
        ),
    )
    op.create_index("ix_scheduled_tasks_institution_id", "scheduled_tasks", ["institution_id"])

    op.add_column(
        "feedback",
        sa.Column(
            "institution_id",
            sa.Uuid(),
            nullable=True,
            server_default=None,
        ),
    )
    op.create_index("ix_feedback_institution_id", "feedback", ["institution_id"])

    op.add_column(
        "admin_action_log",
        sa.Column(
            "institution_id",
            sa.Uuid(),
            nullable=False,
            server_default=_DEFAULT_TENANT,
        ),
    )
    op.create_index("ix_admin_action_log_institution_id", "admin_action_log", ["institution_id"])

    # 2. Create background_jobs table
    op.create_table(
        "background_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("logs", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("params", _JSON, nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
    )
    op.create_index("ix_background_jobs_institution_id", "background_jobs", ["institution_id"])
    op.create_index("ix_background_jobs_status", "background_jobs", ["status"])

    # 3. Create feature_flags table
    op.create_table(
        "feature_flags",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.UniqueConstraint("institution_id", "name", name="uq_feature_flags_inst_name"),
    )
    op.create_index("ix_feature_flags_institution_id", "feature_flags", ["institution_id"])

    # 4. Create prompt_experiments table
    op.create_table(
        "prompt_experiments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("prompt_a_id", sa.Uuid(), nullable=False),
        sa.Column("prompt_b_id", sa.Uuid(), nullable=False),
        sa.Column("evaluation_run_a_id", sa.Uuid(), nullable=True),
        sa.Column("evaluation_run_b_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("results", _JSON, nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
    )
    op.create_index(
        "ix_prompt_experiments_institution_id",
        "prompt_experiments",
        ["institution_id"],
    )

    # 5. Create model_configurations table
    op.create_table(
        "model_configurations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("dense_model", sa.String(length=128), nullable=False),
        sa.Column("sparse_model", sa.String(length=128), nullable=False),
        sa.Column("generation_model", sa.String(length=128), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_by", sa.Uuid(), nullable=False),
    )
    op.create_index(
        "ix_model_configurations_institution_id",
        "model_configurations",
        ["institution_id"],
    )


def downgrade() -> None:
    op.drop_table("model_configurations")
    op.drop_table("prompt_experiments")
    op.drop_table("feature_flags")
    op.drop_table("background_jobs")

    op.drop_index("ix_admin_action_log_institution_id", "admin_action_log")
    op.drop_column("admin_action_log", "institution_id")

    op.drop_index("ix_feedback_institution_id", "feedback")
    op.drop_column("feedback", "institution_id")

    op.drop_index("ix_scheduled_tasks_institution_id", "scheduled_tasks")
    op.drop_column("scheduled_tasks", "institution_id")

    op.drop_index("ix_dictionary_versions_institution_id", "dictionary_versions")
    op.drop_column("dictionary_versions", "institution_id")

    op.drop_index("ix_prompt_versions_institution_id", "prompt_versions")
    op.drop_column("prompt_versions", "institution_id")

    op.drop_index("ix_users_institution_id", "users")
    op.drop_column("users", "institution_id")
