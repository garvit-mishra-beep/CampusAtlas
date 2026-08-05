"""SQLAlchemy 2 declarative base.

The single `MetaData` registry every ORM model will attach to. Kept separate
from engine/session wiring so Alembic can import `Base.metadata` without pulling
in engine construction (which needs a live DATABASE_URL).

A naming convention is set now so that when tables *do* arrive, Alembic emits
stable, predictable constraint/index names — retrofitting a convention onto an
existing schema is painful, so it is fixed on day one.
"""

from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Deterministic constraint naming — important because docs/04_DATABASE.md relies
# on named constraints/indexes (e.g. the partial unique `one_active_version_per_document`).
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Declarative base for all ORM models (none defined in Phase 1)."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
