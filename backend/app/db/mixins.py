"""Reusable ORM column mixins.

Centralizes the UUID primary key and timestamp columns so every model is
consistent (Phase 2 brief §1: UUID PKs, created_at/updated_at everywhere). Kept
in `db` because they are persistence concerns, not domain logic.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column


def _utcnow() -> datetime:
    """Timezone-aware current UTC time — used as a client-side column default."""
    return datetime.now(UTC)


class UUIDPrimaryKeyMixin:
    """UUIDv4 primary key, generated application-side (never hardcoded)."""

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4, sort_order=-100
    )


class TimestampMixin:
    """`created_at` / `updated_at`, timezone-aware.

    Defaults are populated client-side (`default`/`onupdate`) so the value is on
    the instance immediately after flush — no post-flush expiration and no async
    lazy refresh when serializing. `server_default` remains as a DB-level
    backstop for rows inserted outside the ORM (e.g. raw SQL / migrations).
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        server_default=func.now(),
        sort_order=100,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
        sort_order=101,
    )


class CreatedAtMixin:
    """`created_at` only — for append-only records (audit log) that are never
    updated, so an `updated_at` would be misleading."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        server_default=func.now(),
        sort_order=100,
    )
