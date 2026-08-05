"""seed_development_users

Revision ID: 35ff3dfca215
Revises: 0013_document_ownership
Create Date: 2026-07-15 05:10:59.486947+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "35ff3dfca215"
down_revision: str | None = "0013_document_ownership"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO users (id, email, full_name, role, is_active, institution_id, created_at, updated_at) VALUES "
        "('22222222-2222-2222-2222-222222222222', 'student@ti.edu', 'Test Student', 'student', true, '11111111-1111-1111-1111-111111111111', NOW(), NOW()), "
        "('33333333-3333-3333-3333-333333333333', 'teacher@ti.edu', 'Test Teacher', 'Test Teacher', true, '11111111-1111-1111-1111-111111111111', NOW(), NOW()), "
        "('44444444-4444-4444-4444-444444444444', 'admin@ti.edu', 'Test Admin', 'admin', true, '11111111-1111-1111-1111-111111111111', NOW(), NOW()), "
        "('55555555-5555-5555-5555-555555555555', 'super@campus.edu', 'Test Super Admin', 'super_admin', true, '11111111-1111-1111-1111-111111111111', NOW(), NOW()) "
        "ON CONFLICT (id) DO NOTHING"
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM users WHERE id IN ("
        "'22222222-2222-2222-2222-222222222222', "
        "'33333333-3333-3333-3333-333333333333', "
        "'44444444-4444-4444-4444-444444444444', "
        "'55555555-5555-5555-5555-555555555555'"
        ")"
    )
