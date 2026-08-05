"""Principal — the authenticated identity, independent of how it was authenticated.

Every authorization decision is made against a `Principal`. An `AuthProvider`
(X-Actor-Id today, JWT/OAuth tomorrow) is the only thing that constructs one, so the
policy layer and endpoints never know or care which authentication mechanism was used.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from app.iam.permissions import Permission, permissions_for
from app.models.enums import UserRole
from app.models.user import User


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: uuid.UUID
    roles: frozenset[UserRole]
    institution_id: uuid.UUID
    is_active: bool
    display_name: str = ""
    # Subjects a teacher is assigned to (empty until the assignment layer, 16.2).
    assigned_subject_ids: frozenset[uuid.UUID] = field(default_factory=frozenset)

    @property
    def effective_permissions(self) -> frozenset[Permission]:
        out: frozenset[Permission] = frozenset()
        for role in self.roles:
            out |= permissions_for(role)
        return out

    @property
    def is_super_admin(self) -> bool:
        return UserRole.SUPER_ADMIN in self.roles

    @property
    def is_admin(self) -> bool:
        return UserRole.ADMIN in self.roles or self.is_super_admin

    @property
    def is_teacher(self) -> bool:
        return bool(self.roles & {UserRole.TEACHER, UserRole.FACULTY})

    @property
    def is_student(self) -> bool:
        return UserRole.STUDENT in self.roles


def principal_from_user(
    user: User, *, assigned_subject_ids: frozenset[uuid.UUID] | None = None
) -> Principal:
    """Map a persisted `User` to a `Principal`. Roles are a set for forward
    compatibility with a future many-to-many role model; today it's the single
    `user.role` column."""
    return Principal(
        user_id=user.id,
        roles=frozenset({user.role}),
        institution_id=user.institution_id,
        is_active=user.is_active,
        display_name=user.full_name,
        assigned_subject_ids=assigned_subject_ids or frozenset(),
    )
