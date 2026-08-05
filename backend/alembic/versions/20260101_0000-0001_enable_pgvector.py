"""enable pgvector extension

Infrastructure-only migration (ADR-001): creates the `vector` extension so the
database is ready for the dense `vector(1024)` and native `sparsevec` columns
that docs/04_DATABASE.md defines. NO application tables are created here — those
belong to a later phase. This is the sole migration in the Phase 1 foundation.

Revision ID: 0001_enable_pgvector
Revises:
Create Date: 2026-01-01 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_enable_pgvector"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Requires the pgvector extension to be available in the image
    # (docker uses pgvector/pgvector:pg16). >=0.7.0 is needed for `sparsevec`.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS vector")
