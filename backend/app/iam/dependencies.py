"""IAM FastAPI dependencies (Phase 16).

Endpoints depend on these — never on role strings. `CurrentPrincipal` resolves the
identity via the active `AuthProvider` (X-Actor-Id today); `require_*` enforce
authorization via the policy engine and emit an observability event on denial.

Backward compatible: resolution still uses the `X-Actor-Id` header, so existing
clients are unaffected; the legacy `CurrentActor`/`AdminActor` deps remain valid.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Header

from app.core.dependencies import SessionDep
from app.iam.auth_provider import get_auth_provider
from app.iam.metrics import record_authz_event
from app.iam.permissions import Permission
from app.iam.policy import engine
from app.iam.principal import Principal
from app.models.enums import UserRole


async def get_current_principal(
    session: SessionDep,
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
) -> Principal:
    return await get_auth_provider().authenticate(session, actor_id=x_actor_id)


CurrentPrincipal = Annotated[Principal, Depends(get_current_principal)]


def _roles_str(principal: Principal) -> str:
    return ",".join(sorted(r.value for r in principal.roles))


def _require_role(minimum: UserRole) -> Callable[[Principal], Awaitable[Principal]]:
    async def _dep(principal: CurrentPrincipal) -> Principal:
        try:
            engine.require_role_at_least(principal, minimum)
        except Exception:
            record_authz_event(
                decision="deny",
                check=f"role>={minimum.value}",
                principal_id=str(principal.user_id),
                roles=_roles_str(principal),
            )
            raise
        return principal

    return _dep


require_super_admin = _require_role(UserRole.SUPER_ADMIN)
require_admin = _require_role(UserRole.ADMIN)
require_teacher = _require_role(UserRole.TEACHER)
require_student = _require_role(UserRole.STUDENT)

SuperAdminPrincipal = Annotated[Principal, Depends(require_super_admin)]
AdminPrincipal = Annotated[Principal, Depends(require_admin)]
TeacherPrincipal = Annotated[Principal, Depends(require_teacher)]
StudentPrincipal = Annotated[Principal, Depends(require_student)]


def require_permission(permission: Permission) -> Callable[[Principal], Awaitable[Principal]]:
    """Guard on a specific (non-subject-scoped) permission. Subject-scoped
    permissions (teacher uploads etc.) are enforced inside the endpoint via
    `engine.require(principal, perm, subject_id=...)`, which needs request context."""

    async def _dep(principal: CurrentPrincipal) -> Principal:
        try:
            engine.require(principal, permission)
        except Exception:
            record_authz_event(
                decision="deny",
                check=permission.value,
                principal_id=str(principal.user_id),
                roles=_roles_str(principal),
            )
            raise
        return principal

    return _dep
