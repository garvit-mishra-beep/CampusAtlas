"""IAM: add teacher and super_admin roles (Phase 16)

Revision ID: 0011_iam_roles
Revises: 0010_learning_artifacts
Create Date: 2026-01-01 10:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0011_iam_roles"
down_revision: str | None = "0010_learning_artifacts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Postgres 12+ allows ADD VALUE inside a transaction. IF NOT EXISTS keeps this
    # idempotent. FACULTY is retained as a legacy alias of TEACHER.
    op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'teacher'")
    op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'super_admin'")


def downgrade() -> None:
    # Postgres cannot drop enum values without recreating the type; removing them
    # would also orphan any rows using them. Intentionally a no-op.
    pass
