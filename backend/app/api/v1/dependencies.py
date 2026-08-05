"""Actor identification and role authorization for the governance API.

Phase 2 has no auth system yet (Auth.js lands in a later phase). Until then the
acting user is identified by an `X-Actor-Id` header naming an existing user —
this is an explicit, documented stand-in that seams cleanly into real session
auth later, NOT a hardcoded identity. Write endpoints are admin-only
(docs/02_TRD.md §7).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, Header

from app.core.dependencies import SessionDep
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.models.user import User
from app.repositories.user import UserRepository


async def get_current_actor(
    session: SessionDep,
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
) -> User:
    """Resolve the acting user from the `X-Actor-Id` header."""

    if not x_actor_id:
        raise UnauthorizedError("Missing X-Actor-Id header.")
    try:
        actor_id = uuid.UUID(x_actor_id)
    except ValueError as exc:
        raise UnauthorizedError("X-Actor-Id is not a valid UUID.") from exc

    actor = await UserRepository(session).get_by_id(actor_id)
    if actor is None or not actor.is_active:
        raise UnauthorizedError("Unknown or inactive actor.")
    return actor


CurrentActor = Annotated[User, Depends(get_current_actor)]


async def require_admin(actor: CurrentActor) -> User:
    """Gate write/governance endpoints to the admin role (docs/02 §7)."""

    if not actor.is_admin:
        raise ForbiddenError("This action requires the admin role.")
    return actor


AdminActor = Annotated[User, Depends(require_admin)]
