"""Permissions and the role → permission policy (Phase 16).

The single source of truth for *who can do what*. Endpoints reference `Permission`
values through the policy engine; they never inspect role strings. Changing access
rules means editing this map — one auditable place — not hunting through handlers.
"""

from __future__ import annotations

from enum import StrEnum

from app.models.enums import UserRole


class Permission(StrEnum):
    # --- platform / system (SUPER_ADMIN only) ---
    SYSTEM_CONFIG = "system.config"
    STORAGE_MANAGE = "storage.manage"
    APIKEY_MANAGE = "apikey.manage"
    MODEL_CONFIG = "model.config"
    PROMPT_MANAGE = "prompt.manage"

    # --- tenancy / academic structure ---
    UNIVERSITY_CREATE = "university.create"
    DEPARTMENT_MANAGE = "department.manage"
    SEMESTER_MANAGE = "semester.manage"
    SUBJECT_MANAGE = "subject.manage"

    # --- identity / roles ---
    USER_CREATE = "user.create"
    USER_SUSPEND = "user.suspend"
    USER_DELETE = "user.delete"
    ROLE_MANAGE = "role.manage"
    PERMISSION_MANAGE = "permission.manage"

    # --- teacher management ---
    TEACHER_CREATE = "teacher.create"
    TEACHER_DISABLE = "teacher.disable"
    TEACHER_ASSIGN_SUBJECT = "teacher.assign_subject"
    TEACHER_REMOVE_SUBJECT = "teacher.remove_subject"
    TEACHER_TRANSFER_SUBJECT = "teacher.transfer_subject"

    # --- corpus / documents ---
    DOCUMENT_UPLOAD = "document.upload"
    DOCUMENT_DELETE = "document.delete"
    DOCUMENT_REPLACE = "document.replace"
    DOCUMENT_INDEX = "document.index"
    UPLOAD_APPROVE = "upload.approve"
    CORPUS_MANAGE = "corpus.manage"

    # --- quality / operations (view vs manage) ---
    EVALUATION_VIEW = "evaluation.view"
    EVALUATION_MANAGE = "evaluation.manage"
    OBSERVABILITY_VIEW = "observability.view"
    FEEDBACK_VIEW = "feedback.view"
    FEEDBACK_MANAGE = "feedback.manage"
    AUDIT_VIEW = "audit.view"

    # --- analytics ---
    ANALYTICS_VIEW = "analytics.view"  # scoped: teachers see only assigned subjects

    # --- learning (students) ---
    LEARN_USE = "learn.use"  # ask / learn / quiz / flashcards / bookmarks / history
    FEEDBACK_SUBMIT = "feedback.submit"


# Permissions that are meaningful only within a resource scope (e.g. a teacher may
# upload/index/see-analytics *only for their assigned subjects*). The policy engine
# enforces the scope from request context; the base grant here is necessary-not-
# sufficient for these.
SUBJECT_SCOPED: frozenset[Permission] = frozenset(
    {
        Permission.DOCUMENT_UPLOAD,
        Permission.DOCUMENT_INDEX,
        Permission.ANALYTICS_VIEW,
    }
)

_STUDENT: frozenset[Permission] = frozenset({Permission.LEARN_USE, Permission.FEEDBACK_SUBMIT})

_TEACHER: frozenset[Permission] = _STUDENT | frozenset(
    {
        Permission.DOCUMENT_UPLOAD,  # scoped to assigned subjects
        Permission.DOCUMENT_INDEX,  # scoped
        Permission.ANALYTICS_VIEW,  # scoped
        Permission.DOCUMENT_DELETE,  # scoped to own uploads
        Permission.DOCUMENT_REPLACE,  # scoped to own uploads
    }
)

_ADMIN: frozenset[Permission] = _TEACHER | frozenset(
    {
        Permission.DOCUMENT_DELETE,
        Permission.DOCUMENT_REPLACE,
        Permission.UPLOAD_APPROVE,
        Permission.CORPUS_MANAGE,
        Permission.EVALUATION_VIEW,
        Permission.OBSERVABILITY_VIEW,
        Permission.FEEDBACK_VIEW,
        Permission.AUDIT_VIEW,
        Permission.TEACHER_CREATE,
        Permission.TEACHER_DISABLE,
        Permission.TEACHER_ASSIGN_SUBJECT,
        Permission.TEACHER_REMOVE_SUBJECT,
        Permission.TEACHER_TRANSFER_SUBJECT,
        Permission.USER_CREATE,
        Permission.USER_SUSPEND,
        Permission.USER_DELETE,
        Permission.ROLE_MANAGE,
        Permission.DEPARTMENT_MANAGE,
        Permission.SEMESTER_MANAGE,
        Permission.SUBJECT_MANAGE,
    }
)

# SUPER_ADMIN owns the platform — every permission.
_SUPER_ADMIN: frozenset[Permission] = frozenset(Permission)

# Legacy `faculty` maps to teacher-level access (backward compatibility).
ROLE_PERMISSIONS: dict[UserRole, frozenset[Permission]] = {
    UserRole.STUDENT: _STUDENT,
    UserRole.TEACHER: _TEACHER,
    UserRole.FACULTY: _TEACHER,
    UserRole.ADMIN: _ADMIN,
    UserRole.SUPER_ADMIN: _SUPER_ADMIN,
}


def permissions_for(role: UserRole) -> frozenset[Permission]:
    return ROLE_PERMISSIONS.get(role, frozenset())
