"""IAM authorization core — permissions, principal, policy, dependency guards."""

from __future__ import annotations

import uuid

import pytest
from app.core.exceptions import ForbiddenError
from app.iam.dependencies import (
    require_admin,
    require_permission,
    require_student,
    require_super_admin,
    require_teacher,
)
from app.iam.permissions import Permission, permissions_for
from app.iam.policy import engine
from app.iam.principal import Principal, principal_from_user
from app.models.enums import UserRole
from app.models.user import User


def _p(
    role: UserRole,
    *,
    active: bool = True,
    subjects: frozenset[uuid.UUID] = frozenset(),
) -> Principal:
    return Principal(
        user_id=uuid.uuid4(),
        roles=frozenset({role}),
        institution_id=uuid.uuid4(),
        is_active=active,
        assigned_subject_ids=subjects,
    )


# --- policy map -------------------------------------------------------------


def test_role_permissions_layer_correctly() -> None:
    assert Permission.LEARN_USE in permissions_for(UserRole.STUDENT)
    assert Permission.DOCUMENT_UPLOAD not in permissions_for(UserRole.STUDENT)
    assert Permission.DOCUMENT_UPLOAD in permissions_for(UserRole.TEACHER)
    assert Permission.DOCUMENT_DELETE in permissions_for(UserRole.TEACHER)
    assert Permission.DOCUMENT_REPLACE in permissions_for(UserRole.TEACHER)
    assert Permission.UPLOAD_APPROVE not in permissions_for(UserRole.TEACHER)
    assert permissions_for(UserRole.SUPER_ADMIN) == frozenset(Permission)
    assert permissions_for(UserRole.FACULTY) == permissions_for(UserRole.TEACHER)  # legacy alias


# --- principal --------------------------------------------------------------


def test_principal_role_predicates() -> None:
    assert _p(UserRole.ADMIN).is_admin and not _p(UserRole.ADMIN).is_super_admin
    assert _p(UserRole.SUPER_ADMIN).is_admin and _p(UserRole.SUPER_ADMIN).is_super_admin
    assert _p(UserRole.TEACHER).is_teacher and not _p(UserRole.TEACHER).is_admin
    assert _p(UserRole.FACULTY).is_teacher  # legacy
    assert _p(UserRole.STUDENT).is_student


def test_principal_from_user_maps_role_and_institution() -> None:
    inst = uuid.uuid4()
    user = User(
        id=uuid.uuid4(),
        email="t@uni.edu",
        full_name="Prof A",
        role=UserRole.TEACHER,
        is_active=True,
        institution_id=inst,
    )
    p = principal_from_user(user)
    assert p.roles == frozenset({UserRole.TEACHER})
    assert p.institution_id == inst and p.is_teacher


# --- policy engine ----------------------------------------------------------


def test_student_can_learn_not_upload() -> None:
    s = _p(UserRole.STUDENT)
    assert engine.has_permission(s, Permission.LEARN_USE)
    assert not engine.has_permission(s, Permission.DOCUMENT_UPLOAD)


def test_teacher_upload_is_subject_scoped() -> None:
    sid, other = uuid.uuid4(), uuid.uuid4()
    t = _p(UserRole.TEACHER, subjects=frozenset({sid}))
    assert not engine.has_permission(t, Permission.DOCUMENT_UPLOAD)  # no subject context
    assert engine.has_permission(t, Permission.DOCUMENT_UPLOAD, subject_id=sid)  # assigned
    assert not engine.has_permission(
        t, Permission.DOCUMENT_UPLOAD, subject_id=other
    )  # not assigned


def test_admin_upload_is_not_subject_scoped() -> None:
    assert engine.has_permission(_p(UserRole.ADMIN), Permission.DOCUMENT_UPLOAD)


def test_inactive_principal_is_denied_everything() -> None:
    assert not engine.has_permission(_p(UserRole.SUPER_ADMIN, active=False), Permission.LEARN_USE)


def test_role_hierarchy() -> None:
    assert engine.has_role_at_least(_p(UserRole.SUPER_ADMIN), UserRole.ADMIN)
    assert engine.has_role_at_least(_p(UserRole.ADMIN), UserRole.TEACHER)
    assert not engine.has_role_at_least(_p(UserRole.TEACHER), UserRole.ADMIN)
    assert not engine.has_role_at_least(_p(UserRole.STUDENT), UserRole.TEACHER)


# --- dependency guards ------------------------------------------------------


async def test_require_role_deps_allow_and_deny() -> None:
    admin = _p(UserRole.ADMIN)
    assert await require_admin(admin) is admin
    assert await require_teacher(admin) is admin  # admin ≥ teacher
    assert await require_student(admin) is admin
    with pytest.raises(ForbiddenError):
        await require_super_admin(admin)  # admin < super_admin

    with pytest.raises(ForbiddenError):
        await require_admin(_p(UserRole.TEACHER))


async def test_require_permission_dep() -> None:
    dep = require_permission(Permission.CORPUS_MANAGE)
    admin = _p(UserRole.ADMIN)
    assert await dep(admin) is admin
    with pytest.raises(ForbiddenError):
        await dep(_p(UserRole.STUDENT))
