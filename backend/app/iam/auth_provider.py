"""Authentication abstraction (Phase 16).

`AuthProvider.authenticate(...)` turns raw request credentials into a `Principal`.
The X-Actor-Id stand-in is the default implementation; JWT / OAuth / LDAP / SAML
providers implement the same interface and are swapped in via `set_auth_provider`,
with **no change to authorization or endpoints**.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UnauthorizedError
from app.iam.principal import Principal, principal_from_user
from app.models.enums import UserRole
from app.repositories.user import UserRepository


class AuthProvider(ABC):
    """Resolves a Principal from request credentials. Auth only — no authorization."""

    @abstractmethod
    async def authenticate(
        self,
        session: AsyncSession,
        *,
        actor_id: str | None = None,
        bearer_token: str | None = None,
    ) -> Principal: ...


class ActorHeaderAuthProvider(AuthProvider):
    """The development stand-in: identity from the `X-Actor-Id` header naming an
    existing user. Seams cleanly into real session auth later — a JWT provider would
    read `bearer_token` instead and build the same Principal."""

    async def authenticate(
        self,
        session: AsyncSession,
        *,
        actor_id: str | None = None,
        bearer_token: str | None = None,
    ) -> Principal:
        if not actor_id:
            raise UnauthorizedError("Missing X-Actor-Id header.")
        try:
            uid = uuid.UUID(actor_id)
        except ValueError as exc:
            raise UnauthorizedError("X-Actor-Id is not a valid UUID.") from exc
        user = await UserRepository(session).get_by_id(uid)
        if user is None or not user.is_active:
            raise UnauthorizedError("Unknown or inactive actor.")

        assigned_subject_ids: frozenset[uuid.UUID] = frozenset()
        if user.role in (UserRole.TEACHER, UserRole.FACULTY):
            from app.repositories.academic import TeacherAssignmentRepository

            assigned_subject_ids = await TeacherAssignmentRepository(
                session
            ).get_active_subject_ids_by_teacher(user.id)

        return principal_from_user(user, assigned_subject_ids=assigned_subject_ids)


_provider: AuthProvider = ActorHeaderAuthProvider()


def get_auth_provider() -> AuthProvider:
    return _provider


def set_auth_provider(provider: AuthProvider) -> None:
    """Swap the active provider (e.g. install a JWT provider). Authorization code is
    unaffected — it only ever sees a Principal."""
    global _provider
    _provider = provider
