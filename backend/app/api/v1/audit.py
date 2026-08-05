"""Audit-log endpoint (`/api/v1/audit-log`) — admin-only, read-only (docs/03 §10).

The trail is immutable; only listing is exposed. Cursor-paginated per
docs/02 §6.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.v1.dependencies import AdminActor
from app.api.v1.schemas import AuditResponse, PaginatedAudit
from app.core.dependencies import SessionDep
from app.services.audit_service import AuditService

router = APIRouter(prefix="/audit-log", tags=["audit"])


@router.get("", response_model=PaginatedAudit)
async def list_audit_log(
    _actor: AdminActor,
    session: SessionDep,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    cursor: str | None = None,
) -> PaginatedAudit:
    page = await AuditService(session).list_entries(limit=limit, cursor=cursor)
    return PaginatedAudit(
        items=[AuditResponse.from_model(e) for e in page.items],
        next_cursor=page.next_cursor,
    )
