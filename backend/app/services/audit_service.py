"""Audit query service — read access to the immutable audit trail (docs/04 §1.4).

Read-only: there is no method here (or in the repository) that mutates an audit
record.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.repositories.audit import AuditRepository
from app.repositories.pagination import Page


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self._audit = AuditRepository(session)

    async def list_entries(
        self, *, limit: int | None = None, cursor: str | None = None
    ) -> Page[AuditLog]:
        return await self._audit.list_page(limit=limit, cursor=cursor)

    async def list_for_target(self, target_id: uuid.UUID) -> list[AuditLog]:
        return await self._audit.list_for_target(target_id)
