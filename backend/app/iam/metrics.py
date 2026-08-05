"""IAM observability — authorization decisions on the app.metrics logger.

Feeds the existing observability platform: permission failures, unauthorized
requests, and role/permission checks. No PII beyond the actor id.
"""

from __future__ import annotations

import uuid

from app.core.logging import get_logger

_metrics_logger = get_logger("app.metrics")


def record_authz_event(
    *,
    decision: str,  # allow | deny
    check: str,  # the permission or role required
    principal_id: str,
    roles: str,
) -> None:
    _metrics_logger.info(
        f"authz.{decision}",
        extra={
            "metric": "iam_authorization",
            "decision": decision,
            "check": check,
            "principal_id": principal_id,
            "roles": roles,
        },
    )


def record_department_created(
    department_id: uuid.UUID, code: str, institution_id: uuid.UUID, latency_ms: float
) -> None:
    _metrics_logger.info(
        "academic.department.created",
        extra={
            "metric": "department_created",
            "department_id": str(department_id),
            "code": code,
            "institution_id": str(institution_id),
            "latency_ms": latency_ms,
        },
    )


def record_semester_created(
    semester_id: uuid.UUID, number: int, department_id: uuid.UUID, latency_ms: float
) -> None:
    _metrics_logger.info(
        "academic.semester.created",
        extra={
            "metric": "semester_created",
            "semester_id": str(semester_id),
            "number": number,
            "department_id": str(department_id),
            "latency_ms": latency_ms,
        },
    )


def record_subject_created(
    subject_id: uuid.UUID, code: str, semester_id: uuid.UUID, latency_ms: float
) -> None:
    _metrics_logger.info(
        "academic.subject.created",
        extra={
            "metric": "subject_created",
            "subject_id": str(subject_id),
            "code": code,
            "semester_id": str(semester_id),
            "latency_ms": latency_ms,
        },
    )


def record_assignment_event(
    action: str,
    assignment_id: uuid.UUID,
    teacher_id: uuid.UUID,
    subject_id: uuid.UUID,
    latency_ms: float,
) -> None:
    _metrics_logger.info(
        f"academic.assignment.{action}",
        extra={
            "metric": f"assignment_{action}",
            "assignment_id": str(assignment_id),
            "teacher_id": str(teacher_id),
            "subject_id": str(subject_id),
            "latency_ms": latency_ms,
        },
    )


def record_transfer(
    subject_id: uuid.UUID,
    from_teacher_id: uuid.UUID,
    to_teacher_id: uuid.UUID,
    latency_ms: float,
) -> None:
    _metrics_logger.info(
        "academic.assignment.transfer",
        extra={
            "metric": "assignment_transfer",
            "subject_id": str(subject_id),
            "from_teacher_id": str(from_teacher_id),
            "to_teacher_id": str(to_teacher_id),
            "latency_ms": latency_ms,
        },
    )


def record_validation_failure(reason: str, details: dict) -> None:
    _metrics_logger.info(
        "academic.validation.failure",
        extra={
            "metric": "validation_failure",
            "reason": reason,
            **{k: str(v) for k, v in details.items()},
        },
    )


def record_repository_latency(repository: str, operation: str, latency_ms: float) -> None:
    _metrics_logger.info(
        "academic.repository.latency",
        extra={
            "metric": "repository_latency",
            "repository": repository,
            "operation": operation,
            "latency_ms": latency_ms,
        },
    )


def record_permission_lookup(
    principal_id: uuid.UUID, permission: str, decision: bool, latency_ms: float
) -> None:
    _metrics_logger.info(
        "authz.lookup",
        extra={
            "metric": "permission_lookup",
            "principal_id": str(principal_id),
            "permission": permission,
            "decision": "allow" if decision else "deny",
            "latency_ms": latency_ms,
        },
    )


def record_upload_success(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    uploader_id: uuid.UUID,
    subject_id: uuid.UUID,
    latency_ms: float,
) -> None:
    _metrics_logger.info(
        "document.upload.success",
        extra={
            "metric": "upload_success",
            "document_id": str(document_id),
            "version_id": str(version_id),
            "uploader_id": str(uploader_id),
            "subject_id": str(subject_id),
            "latency_ms": latency_ms,
        },
    )


def record_upload_failed(
    uploader_id: uuid.UUID,
    reason: str,
) -> None:
    _metrics_logger.info(
        "document.upload.failed",
        extra={
            "metric": "upload_failed",
            "uploader_id": str(uploader_id),
            "reason": reason,
        },
    )


def record_upload_rejected(
    uploader_id: uuid.UUID,
    reason: str,
    details: dict,
) -> None:
    _metrics_logger.info(
        "document.upload.rejected",
        extra={
            "metric": "upload_rejected",
            "uploader_id": str(uploader_id),
            "reason": reason,
            **{k: str(v) for k, v in details.items()},
        },
    )


def record_version_replacement(
    document_id: uuid.UUID,
    new_version_id: uuid.UUID,
    actor_id: uuid.UUID,
    latency_ms: float,
) -> None:
    _metrics_logger.info(
        "document.replace.success",
        extra={
            "metric": "version_replacement",
            "document_id": str(document_id),
            "new_version_id": str(new_version_id),
            "actor_id": str(actor_id),
            "latency_ms": latency_ms,
        },
    )


def record_delete_operation(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> None:
    _metrics_logger.info(
        "document.delete.success",
        extra={
            "metric": "delete_operation",
            "document_id": str(document_id),
            "version_id": str(version_id),
            "actor_id": str(actor_id),
        },
    )
