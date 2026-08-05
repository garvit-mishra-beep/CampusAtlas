"""Audit repository — append-only persistence for `AuditLog`.

Exposes create + read ONLY. There is deliberately no update or delete method:
the audit trail is immutable (docs/04 §1.4), and the absence of a mutation path
is the enforcement.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.models.enums import AuditAction, AuditTargetType
from app.repositories.pagination import CursorKey, Page, clamp_limit


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(
        self,
        *,
        actor_id: uuid.UUID | None,
        action: AuditAction,
        target_id: uuid.UUID,
        target_type: AuditTargetType,
        metadata: dict[str, Any] | None = None,
    ) -> AuditLog:
        """Append an audit entry. Called within the same transaction as the
        governance action it records (docs/03 §5)."""

        entry = AuditLog(
            actor_id=actor_id,
            action=action,
            target_id=target_id,
            event_metadata={"target_type": target_type.value, **(metadata or {})},
        )
        self._session.add(entry)
        await self._session.flush()
        return entry

    async def list_page(
        self, *, limit: int | None = None, cursor: str | None = None
    ) -> Page[AuditLog]:
        size = clamp_limit(limit)
        stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        if cursor is not None:
            key = CursorKey.decode(cursor)
            stmt = stmt.where(
                or_(
                    AuditLog.created_at < key.created_at,
                    and_(AuditLog.created_at == key.created_at, AuditLog.id < key.id),
                )
            )

        result = await self._session.execute(stmt.limit(size + 1))
        rows = list(result.scalars().all())
        next_cursor: str | None = None
        if len(rows) > size:
            rows = rows[:size]
            last = rows[-1]
            next_cursor = CursorKey(created_at=last.created_at, id=last.id).encode()
        return Page(items=rows, next_cursor=next_cursor)

    async def list_for_target(self, target_id: uuid.UUID) -> list[AuditLog]:
        result = await self._session.execute(
            select(AuditLog).where(AuditLog.target_id == target_id).order_by(AuditLog.created_at)
        )
        return list(result.scalars().all())
