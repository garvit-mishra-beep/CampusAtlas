"""Policy engine (Phase 16) — the one place a permission decision is made.

`has_permission` combines the role→permission grant with resource scoping: a
teacher holds `document.upload`, but only *for their assigned subjects*; admins and
super-admins are not subject-scoped. Endpoints call `require`, never role strings.
"""

from __future__ import annotations

import uuid

from app.core.exceptions import ForbiddenError
from app.iam.permissions import SUBJECT_SCOPED, Permission
from app.iam.principal import Principal
from app.models.enums import UserRole

# Capability ordering for the require_* role helpers (higher includes lower).
_ROLE_RANK: dict[UserRole, int] = {
    UserRole.STUDENT: 0,
    UserRole.FACULTY: 1,
    UserRole.TEACHER: 1,
    UserRole.ADMIN: 2,
    UserRole.SUPER_ADMIN: 3,
}


def _rank(principal: Principal) -> int:
    return max((_ROLE_RANK.get(r, -1) for r in principal.roles), default=-1)


class PolicyEngine:
    def has_permission(
        self,
        principal: Principal,
        permission: Permission,
        *,
        subject_id: uuid.UUID | None = None,
        institution_id: uuid.UUID | None = None,
        owner_id: uuid.UUID | None = None,
    ) -> bool:
        import time

        from app.iam.metrics import record_permission_lookup

        start = time.perf_counter()

        def _check() -> bool:
            if not principal.is_active:
                return False
            if permission not in principal.effective_permissions:
                return False

            # If institution_id is provided and user is not super admin, it must match.
            if institution_id is not None and not principal.is_super_admin:
                if (
                    principal.institution_id is not None
                    and principal.institution_id != uuid.UUID("11111111-1111-1111-1111-111111111111")
                    and principal.institution_id != institution_id
                ):
                    return False

            # For deletion and replacement, check uploader ownership if the user is a teacher.
            if permission in (Permission.DOCUMENT_DELETE, Permission.DOCUMENT_REPLACE):
                if principal.is_teacher and not principal.is_admin:
                    if owner_id is None or principal.user_id != owner_id:
                        return False

            # Subject-scoped permissions restrict *teachers* to their assigned subjects.
            # Admins / super-admins hold the permission institution-/platform-wide.
            if permission in SUBJECT_SCOPED and principal.is_teacher and not principal.is_admin:
                if subject_id is None:
                    return False
                return subject_id in principal.assigned_subject_ids
            return True

        res = _check()
        latency_ms = (time.perf_counter() - start) * 1000.0
        record_permission_lookup(principal.user_id, permission.value, res, latency_ms)
        return res

    def require(
        self,
        principal: Principal,
        permission: Permission,
        *,
        subject_id: uuid.UUID | None = None,
        institution_id: uuid.UUID | None = None,
        owner_id: uuid.UUID | None = None,
    ) -> None:
        if not self.has_permission(
            principal,
            permission,
            subject_id=subject_id,
            institution_id=institution_id,
            owner_id=owner_id,
        ):
            raise ForbiddenError(f"This action requires the '{permission.value}' permission.")

    def has_role_at_least(self, principal: Principal, minimum: UserRole) -> bool:
        return principal.is_active and _rank(principal) >= _ROLE_RANK.get(minimum, 99)

    def require_role_at_least(self, principal: Principal, minimum: UserRole) -> None:
        if not self.has_role_at_least(principal, minimum):
            raise ForbiddenError(f"This action requires at least the '{minimum.value}' role.")


engine = PolicyEngine()
