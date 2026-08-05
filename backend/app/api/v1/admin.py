"""Operations & Administration API (`/api/v1/admin`) — Phase 12 Extensions.

Every endpoint requires the administrator role and audits state-changing actions.
All operations are multi-tenant and isolated by `actor.institution_id`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.repository import AdminRepository
from app.admin.services import (
    AdminAuditService,
    AnalyticsService,
    ConfigSnapshotService,
    DictionaryService,
    FeatureFlagService,
    FeedbackService,
    JobService,
    ModelRollbackService,
    ModelService,
    PromptExperimentService,
    PromptService,
    ScheduleService,
    SystemService,
)
from app.api.v1.dependencies import AdminActor, CurrentActor
from app.core.dependencies import ArqDep, SessionDep, SettingsDep
from app.core.exceptions import NotFoundError
from app.iam.dependencies import AdminPrincipal
from app.iam.permissions import Permission
from app.iam.policy import engine
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.document import DocumentRepository
from app.repositories.evaluation import EvaluationRepository
from app.services.academic import TeacherAssignmentService
from app.services.admin_portal import AdminPortalService
from app.services.version_service import VersionService

router = APIRouter(prefix="/admin", tags=["admin"])


def _admin(
    session: AsyncSession, institution_id: uuid.UUID
) -> tuple[AdminRepository, AdminAuditService]:
    repo = AdminRepository(session)
    return repo, AdminAuditService(repo, institution_id)


# --- corpus -----------------------------------------------------------------


@router.get("/corpus/analytics")
async def corpus_analytics(actor: AdminActor, session: SessionDep) -> dict[str, Any]:
    return await AnalyticsService(AdminRepository(session), actor.institution_id).corpus()


@router.get("/corpus/documents/{document_id}/versions")
async def document_versions(
    document_id: uuid.UUID, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    versions = await VersionService(session).list_versions(document_id)
    return {
        "document_id": str(document_id),
        "versions": [
            {
                "id": str(v.id),
                "version_number": v.version_number,
                "status": v.lifecycle_status.value,
                "effective_date": v.effective_date.isoformat(),
                "publication_date": v.publication_date.isoformat() if v.publication_date else None,
            }
            for v in versions
        ],
    }


# Deprecated synchronous/legacy POST /admin/corpus/documents/{id}/reindex
# Restructured endpoints now go under POST /admin/jobs/*
@router.post("/corpus/documents/{document_id}/reindex")
async def reindex_document(
    document_id: uuid.UUID, actor: AdminActor, session: SessionDep, arq: ArqDep
) -> dict[str, Any]:
    doc = await DocumentRepository(session).get_by_id(document_id)
    if doc is None:
        raise NotFoundError("Document not found.")
    job = await arq.enqueue_job("index_document", document_id=str(document_id))
    _, audit = _admin(session, actor.institution_id)
    await audit.record(
        actor_id=actor.id,
        action="reindex",
        resource="corpus",
        resource_id=str(document_id),
        new_state={"job_id": getattr(job, "job_id", None)},
    )
    return {"document_id": str(document_id), "queued": job is not None}


# --- governance -------------------------------------------------------------

_GOVERNANCE_ACTIONS = ("publish", "replace", "retire")


@router.post("/governance/documents/{document_id}/versions/{version_id}/{action}")
async def governance_transition(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    action: str,
    actor: AdminActor,
    session: SessionDep,
) -> dict[str, Any]:
    if action not in _GOVERNANCE_ACTIONS:
        raise NotFoundError(f"Unknown governance action: {action}")
    service = VersionService(session)
    method = {
        "publish": service.publish_version,
        "replace": service.replace_version,
        "retire": service.retire_version,
    }[action]
    version = await method(actor_id=actor.id, document_id=document_id, version_id=version_id)
    _, audit = _admin(session, actor.institution_id)
    await audit.record(
        actor_id=actor.id,
        action=action,
        resource="governance",
        resource_id=str(version_id),
        new_state={"status": version.lifecycle_status.value},
    )
    return {"version_id": str(version.id), "status": version.lifecycle_status.value}


# --- evaluation (reuse Phase 9) ---------------------------------------------


@router.get("/evaluation/history")
async def evaluation_history(actor: AdminActor, session: SessionDep) -> dict[str, Any]:
    runs = await EvaluationRepository(session).list_recent(limit=50)
    return {
        "runs": [
            {
                "run_id": str(r.id),
                "created_at": r.created_at.isoformat(),
                "build_label": r.build_label,
                "scope": r.scope,
                "passed": r.passed,
                "governance_accuracy": r.governance_accuracy,
                "hallucination_rate": r.hallucination_rate,
            }
            for r in runs
        ]
    }


@router.get("/evaluation/report/{run_id}")
async def evaluation_report(
    run_id: uuid.UUID, _a: AdminActor, session: SessionDep
) -> dict[str, Any]:
    run = await EvaluationRepository(session).get(run_id)
    if run is None:
        raise NotFoundError("Evaluation run not found.")
    return run.report


# --- models -----------------------------------------------------------------


@router.get("/models")
async def models(actor: AdminActor, session: SessionDep, settings: SettingsDep) -> dict[str, Any]:
    # Check if there is an active DB-based config first
    repo = AdminRepository(session)
    db_config = await repo.get_active_model_config(actor.institution_id)
    if db_config:
        return {
            "embedding": {"provider": "fake", "model": db_config.dense_model},
            "reranker": {"model": db_config.sparse_model, "enabled": True},
            "generation": {
                "provider": "fake",
                "model": db_config.generation_model,
                "enabled": True,
            },
        }
    return ModelService(settings).view()


@router.post("/models/change")
async def change_model(
    payload: ModelChangeRequest, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = ModelRollbackService(repo, audit, actor.institution_id)
    config = await service.change(
        actor_id=actor.id,
        dense_model=payload.dense_model,
        sparse_model=payload.sparse_model,
        generation_model=payload.generation_model,
    )
    return {
        "id": str(config.id),
        "dense_model": config.dense_model,
        "generation_model": config.generation_model,
        "active": config.active,
        "version": config.version,
    }


@router.post("/models/rollback")
async def rollback_model(actor: AdminActor, session: SessionDep) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = ModelRollbackService(repo, audit, actor.institution_id)
    config = await service.rollback(actor_id=actor.id)
    return {
        "id": str(config.id),
        "dense_model": config.dense_model,
        "generation_model": config.generation_model,
        "active": config.active,
        "version": config.version,
    }


# --- prompts ----------------------------------------------------------------


class PromptCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    template: str = Field(min_length=1)


class PromptExperimentCreate(BaseModel):
    prompt_a_id: uuid.UUID
    prompt_b_id: uuid.UUID


class ModelChangeRequest(BaseModel):
    dense_model: str
    sparse_model: str
    generation_model: str


@router.get("/prompts")
async def list_prompts(
    actor: AdminActor, session: SessionDep, name: str | None = None
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    rows = await PromptService(repo, audit, actor.institution_id).list(name=name)
    return {
        "prompts": [
            {"id": str(r.id), "name": r.name, "version": r.version, "active": r.active}
            for r in rows
        ]
    }


@router.post("/prompts")
async def create_prompt(
    payload: PromptCreate, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = PromptService(repo, audit, actor.institution_id)
    problems = service.validate(payload.template)
    if problems:
        from app.core.exceptions import AppError

        raise AppError("; ".join(problems), code="invalid_prompt", status_code=400)
    row = await service.create(actor_id=actor.id, name=payload.name, template=payload.template)
    return {"id": str(row.id), "name": row.name, "version": row.version, "active": row.active}


@router.post("/prompts/{prompt_id}/activate")
async def activate_prompt(
    prompt_id: uuid.UUID, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    row = await PromptService(repo, audit, actor.institution_id).activate(
        actor_id=actor.id, prompt_id=prompt_id
    )
    return {"id": str(row.id), "active": row.active, "version": row.version}


@router.post("/prompts/{prompt_id}/rollback")
async def rollback_prompt(
    prompt_id: uuid.UUID, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    row = await PromptService(repo, audit, actor.institution_id).rollback(
        actor_id=actor.id, prompt_id=prompt_id
    )
    return {"id": str(row.id), "active": row.active, "version": row.version}


@router.get("/prompts/compare")
async def compare_prompts(
    a: uuid.UUID, b: uuid.UUID, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    return await PromptService(repo, audit, actor.institution_id).compare(a, b)


@router.post("/prompts/experiment")
async def create_prompt_experiment(
    payload: PromptExperimentCreate, actor: AdminActor, session: SessionDep, arq: ArqDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = PromptExperimentService(repo, audit, arq, actor.institution_id)
    exp = await service.create(
        actor_id=actor.id, prompt_a_id=payload.prompt_a_id, prompt_b_id=payload.prompt_b_id
    )
    return {"id": str(exp.id), "status": exp.status}


@router.get("/prompts/experiment/{experiment_id}")
async def get_prompt_experiment(
    experiment_id: uuid.UUID, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    exp = await PromptExperimentService(
        repo, audit, None, actor.institution_id  # type: ignore
    ).get(experiment_id)
    return {
        "id": str(exp.id),
        "status": exp.status,
        "prompt_a_id": str(exp.prompt_a_id),
        "prompt_b_id": str(exp.prompt_b_id),
        "evaluation_run_a_id": str(exp.evaluation_run_a_id) if exp.evaluation_run_a_id else None,
        "evaluation_run_b_id": str(exp.evaluation_run_b_id) if exp.evaluation_run_b_id else None,
        "results": exp.results,
    }


# --- dictionary -------------------------------------------------------------


class DictionaryCreate(BaseModel):
    kind: str = Field(min_length=1, max_length=48)
    entries: dict[str, Any]
    activate: bool = False


@router.get("/dictionary")
async def list_dictionaries(
    actor: AdminActor, session: SessionDep, kind: str | None = None
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    rows = await DictionaryService(repo, audit, actor.institution_id).list(kind=kind)
    return {
        "dictionaries": [
            {"id": str(r.id), "kind": r.kind, "version": r.version, "active": r.active}
            for r in rows
        ]
    }


@router.post("/dictionary")
async def create_dictionary(
    payload: DictionaryCreate, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    row = await DictionaryService(repo, audit, actor.institution_id).create(
        actor_id=actor.id, kind=payload.kind, entries=payload.entries, activate=payload.activate
    )
    return {"id": str(row.id), "kind": row.kind, "version": row.version, "active": row.active}


@router.post("/dictionary/{dictionary_id}/activate")
async def activate_dictionary(
    dictionary_id: uuid.UUID, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    row = await DictionaryService(repo, audit, actor.institution_id).activate(
        actor_id=actor.id, dictionary_id=dictionary_id
    )
    return {"id": str(row.id), "kind": row.kind, "active": row.active}


@router.get("/dictionary/{kind}/export")
async def export_dictionary(kind: str, actor: AdminActor, session: SessionDep) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    return await DictionaryService(repo, audit, actor.institution_id).export(kind)


# --- feedback ---------------------------------------------------------------

_FEEDBACK_TYPES = {
    "helpful",
    "not_helpful",
    "report_incorrect",
    "missing_citation",
    "poor_explanation",
    "missing_information",
}


class FeedbackSubmit(BaseModel):
    feedback_type: str
    question: str
    answer: str | None = None
    comment: str | None = None
    pipeline_version: str | None = None
    citations: list[Any] | None = None
    retrieved_context: dict[str, Any] | None = None


@router.post("/feedback")
async def submit_feedback(
    payload: FeedbackSubmit, actor: CurrentActor, session: SessionDep
) -> dict[str, Any]:
    if payload.feedback_type not in _FEEDBACK_TYPES:
        from app.core.exceptions import AppError

        raise AppError("Unknown feedback type.", code="invalid_feedback", status_code=400)
    repo = AdminRepository(session)
    row = await FeedbackService(repo, actor.institution_id).submit(
        actor_id=actor.id,
        feedback_type=payload.feedback_type,
        question=payload.question,
        answer=payload.answer,
        comment=payload.comment,
        pipeline_version=payload.pipeline_version,
        citations=payload.citations,
        retrieved_context=payload.retrieved_context,
    )
    return {"id": str(row.id), "feedback_type": row.feedback_type}


@router.get("/feedback")
async def review_feedback(
    actor: AdminActor, session: SessionDep, feedback_type: str | None = None
) -> dict[str, Any]:
    rows = await FeedbackService(AdminRepository(session), actor.institution_id).review(
        feedback_type=feedback_type
    )
    return {
        "feedback": [
            {"id": str(r.id), "type": r.feedback_type, "question": r.question, "comment": r.comment}
            for r in rows
        ]
    }


@router.get("/feedback/summary")
async def feedback_summary(actor: AdminActor, session: SessionDep) -> dict[str, int]:
    return await FeedbackService(AdminRepository(session), actor.institution_id).counts()


# --- analytics --------------------------------------------------------------


@router.get("/analytics/corpus")
async def analytics_corpus(actor: AdminActor, session: SessionDep) -> dict[str, Any]:
    return await AnalyticsService(AdminRepository(session), actor.institution_id).corpus()


@router.get("/analytics/quality")
async def analytics_quality(actor: AdminActor, session: SessionDep) -> dict[str, float]:
    return AnalyticsService(AdminRepository(session), actor.institution_id).ai_quality()


# --- audit ------------------------------------------------------------------


@router.get("/audit")
async def list_admin_audit(
    actor: AdminActor, session: SessionDep, resource: str | None = None
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    rows = await audit.list(resource=resource)
    return {
        "actions": [
            {
                "id": str(r.id),
                "created_at": r.created_at.isoformat(),
                "actor_id": str(r.actor_id),
                "action": r.action,
                "resource": r.resource,
                "resource_id": r.resource_id,
                "trace_id": r.trace_id,
            }
            for r in rows
        ]
    }


# --- scheduling -------------------------------------------------------------


class ScheduleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    operation: str = Field(min_length=1, max_length=64)
    cron: str = Field(min_length=1, max_length=64)
    params: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


@router.get("/system/schedules")
async def list_schedules(actor: AdminActor, session: SessionDep) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    tasks = await ScheduleService(repo, audit, actor.institution_id).list()
    return {
        "schedules": [
            {
                "id": str(t.id),
                "name": t.name,
                "operation": t.operation,
                "cron": t.cron,
                "enabled": t.enabled,
            }
            for t in tasks
        ]
    }


@router.post("/system/schedules")
async def create_schedule(
    payload: ScheduleCreate, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    task = await ScheduleService(repo, audit, actor.institution_id).create(
        actor_id=actor.id,
        name=payload.name,
        operation=payload.operation,
        cron=payload.cron,
        params=payload.params,
        enabled=payload.enabled,
    )
    return {"id": str(task.id), "name": task.name, "operation": task.operation}


@router.delete("/system/schedules/{task_id}")
async def delete_schedule(
    task_id: uuid.UUID, actor: AdminActor, session: SessionDep
) -> dict[str, bool]:
    repo, audit = _admin(session, actor.institution_id)
    deleted = await ScheduleService(repo, audit, actor.institution_id).delete(
        actor_id=actor.id, task_id=task_id
    )
    if not deleted:
        raise NotFoundError("Scheduled task not found.")
    return {"deleted": True}


# --- system -----------------------------------------------------------------


@router.get("/system/status")
async def system_status(_a: AdminActor, settings: SettingsDep) -> dict[str, Any]:
    return await SystemService(settings).status()


# --- Phase 12 Extensions Endpoint Routers -----------------------------------


class JobCreateRequest(BaseModel):
    type: str
    params: dict[str, Any] = Field(default_factory=dict)


class FeatureFlagUpdate(BaseModel):
    name: str
    enabled: bool


class ConfigImportPayload(BaseModel):
    data: dict[str, Any]


@router.get("/jobs")
async def list_jobs(actor: AdminActor, session: SessionDep, arq: ArqDep) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = JobService(repo, audit, arq, actor.institution_id)
    jobs = await service.list()
    return {
        "jobs": [
            {
                "id": str(j.id),
                "type": j.type,
                "status": j.status,
                "progress": j.progress,
                "logs": j.logs,
                "error_message": j.error_message,
                "params": j.params,
            }
            for j in jobs
        ]
    }


@router.post("/jobs")
async def create_job(
    payload: JobCreateRequest, actor: AdminActor, session: SessionDep, arq: ArqDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = JobService(repo, audit, arq, actor.institution_id)
    job = await service.create(actor_id=actor.id, type=payload.type, params=payload.params)
    return {
        "id": str(job.id),
        "type": job.type,
        "status": job.status,
        "progress": job.progress,
    }


@router.get("/jobs/{job_id}")
async def get_job(
    job_id: uuid.UUID, actor: AdminActor, session: SessionDep, arq: ArqDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = JobService(repo, audit, arq, actor.institution_id)
    j = await service.get(job_id)
    return {
        "id": str(j.id),
        "type": j.type,
        "status": j.status,
        "progress": j.progress,
        "logs": j.logs,
        "error_message": j.error_message,
        "params": j.params,
    }


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(
    job_id: uuid.UUID, actor: AdminActor, session: SessionDep, arq: ArqDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = JobService(repo, audit, arq, actor.institution_id)
    j = await service.cancel(actor_id=actor.id, job_id=job_id)
    return {"id": str(j.id), "status": j.status}


@router.post("/jobs/{job_id}/retry")
async def retry_job(
    job_id: uuid.UUID, actor: AdminActor, session: SessionDep, arq: ArqDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = JobService(repo, audit, arq, actor.institution_id)
    j = await service.retry(actor_id=actor.id, job_id=job_id)
    return {
        "id": str(j.id),
        "type": j.type,
        "status": j.status,
        "progress": j.progress,
    }


@router.get("/features")
async def list_features(actor: AdminActor, session: SessionDep) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = FeatureFlagService(repo, audit, actor.institution_id)
    flags = await service.list()
    return {"features": [{"name": f.name, "enabled": f.enabled} for f in flags]}


@router.post("/features")
async def toggle_feature(
    payload: FeatureFlagUpdate, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = FeatureFlagService(repo, audit, actor.institution_id)
    flag = await service.set(actor_id=actor.id, name=payload.name, enabled=payload.enabled)
    return {"name": flag.name, "enabled": flag.enabled}


@router.get("/config/export")
async def export_config(actor: AdminActor, session: SessionDep) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = ConfigSnapshotService(repo, audit, actor.institution_id)
    return await service.export_snapshot()


@router.post("/config/import")
async def import_config(
    payload: ConfigImportPayload, actor: AdminActor, session: SessionDep
) -> dict[str, Any]:
    repo, audit = _admin(session, actor.institution_id)
    service = ConfigSnapshotService(repo, audit, actor.institution_id)
    await service.import_snapshot(actor_id=actor.id, data=payload.data)
    return {"imported": True}


# --- Phase 16.4 Admin-portal APIs ---


class TeacherCreateRequest(BaseModel):
    email: str = Field(..., description="Email of the teacher user to create")
    full_name: str = Field(..., description="Full name of the teacher user")
    is_active: bool = True


class UserCreateRequest(BaseModel):
    email: str = Field(..., description="Email of the user to create")
    full_name: str = Field(..., description="Full name of the user")
    role: UserRole = Field(..., description="Access role of the user")
    is_active: bool = True


class UserRoleUpdateRequest(BaseModel):
    role: UserRole = Field(..., description="New access role for the user")


class UserSuspendRequest(BaseModel):
    suspend: bool = Field(..., description="Set to True to suspend the user; False to activate")


class TeacherAssignmentCreateRequest(BaseModel):
    teacher_id: uuid.UUID
    subject_id: uuid.UUID
    effective_from: datetime = Field(default_factory=lambda: datetime.now(UTC))
    effective_to: datetime | None = None
    reason: str = "Initial assignment"


class TeacherAssignmentRemoveRequest(BaseModel):
    reason: str = Field(..., description="Reason for removing the teacher assignment")


class TeacherAssignmentTransferRequest(BaseModel):
    subject_id: uuid.UUID
    from_teacher_id: uuid.UUID
    to_teacher_id: uuid.UUID
    effective_from: datetime = Field(default_factory=lambda: datetime.now(UTC))
    effective_to: datetime | None = None
    reason: str = "Transfer"


@router.post("/teachers")
async def create_teacher(
    payload: TeacherCreateRequest,
    principal: AdminPrincipal,
    session: SessionDep,
) -> dict[str, Any]:
    engine.require(principal, Permission.TEACHER_CREATE)
    service = AdminPortalService(session)
    user = await service.create_user(
        actor=principal,
        email=payload.email,
        full_name=payload.full_name,
        role=UserRole.TEACHER,
        is_active=payload.is_active,
    )
    await session.commit()
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value if hasattr(user.role, "value") else str(user.role),
        "is_active": user.is_active,
        "institution_id": str(user.institution_id),
    }


@router.post("/teachers/assignments")
async def assign_teacher_subject(
    payload: TeacherAssignmentCreateRequest,
    principal: AdminPrincipal,
    session: SessionDep,
) -> dict[str, Any]:
    engine.require(principal, Permission.TEACHER_ASSIGN_SUBJECT)
    service = TeacherAssignmentService(session)
    ta = await service.assign_teacher(
        actor_id=principal.user_id,
        teacher_id=payload.teacher_id,
        subject_id=payload.subject_id,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        reason=payload.reason,
    )
    await session.commit()
    return {
        "id": str(ta.id),
        "teacher_id": str(ta.teacher_id),
        "subject_id": str(ta.subject_id),
        "active": ta.active,
        "effective_from": ta.effective_from.isoformat(),
        "effective_to": ta.effective_to.isoformat() if ta.effective_to else None,
    }


@router.post("/teachers/assignments/{assignment_id}/remove")
async def remove_teacher_subject(
    assignment_id: uuid.UUID,
    payload: TeacherAssignmentRemoveRequest,
    principal: AdminPrincipal,
    session: SessionDep,
) -> dict[str, Any]:
    engine.require(principal, Permission.TEACHER_REMOVE_SUBJECT)
    service = TeacherAssignmentService(session)

    # Validate tenant boundary before making change
    ta = await service._assign_repo.get_by_id(assignment_id)
    if ta and not principal.is_super_admin and ta.institution_id != principal.institution_id:
        from app.core.exceptions import AppError

        raise AppError("Access denied: Tenant isolation mismatch.", status_code=403)

    await service.remove_assignment(
        actor_id=principal.user_id,
        assignment_id=assignment_id,
        reason=payload.reason,
    )
    await session.commit()
    return {"success": True}


@router.post("/teachers/assignments/transfer")
async def transfer_teacher_subject(
    payload: TeacherAssignmentTransferRequest,
    principal: AdminPrincipal,
    session: SessionDep,
) -> dict[str, Any]:
    engine.require(principal, Permission.TEACHER_TRANSFER_SUBJECT)
    service = TeacherAssignmentService(session)

    # Validate tenant boundary on source assignment before making change
    ta = await service._assign_repo.get_active_by_teacher_and_subject(
        payload.from_teacher_id, payload.subject_id
    )
    if ta and not principal.is_super_admin and ta.institution_id != principal.institution_id:
        from app.core.exceptions import AppError

        raise AppError("Access denied: Tenant isolation mismatch.", status_code=403)

    new_ta = await service.transfer_subject(
        actor_id=principal.user_id,
        subject_id=payload.subject_id,
        from_teacher_id=payload.from_teacher_id,
        to_teacher_id=payload.to_teacher_id,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        reason=payload.reason,
    )
    await session.commit()
    return {
        "id": str(new_ta.id),
        "teacher_id": str(new_ta.teacher_id),
        "subject_id": str(new_ta.subject_id),
        "active": new_ta.active,
        "effective_from": new_ta.effective_from.isoformat(),
        "effective_to": new_ta.effective_to.isoformat() if new_ta.effective_to else None,
    }


@router.get("/users")
async def list_institution_users(
    principal: AdminPrincipal,
    session: SessionDep,
    role: UserRole | None = None,
) -> dict[str, Any]:
    engine.require(principal, Permission.ROLE_MANAGE)
    stmt = select(User).where(User.institution_id == principal.institution_id)
    if role:
        stmt = stmt.where(User.role == role)
    stmt = stmt.order_by(User.email)
    users = (await session.execute(stmt)).scalars().all()
    return {
        "users": [
            {
                "id": str(u.id),
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role.value if hasattr(u.role, "value") else str(u.role),
                "is_active": u.is_active,
                "institution_id": str(u.institution_id),
            }
            for u in users
        ]
    }


@router.post("/users")
async def create_institution_user(
    payload: UserCreateRequest,
    principal: AdminPrincipal,
    session: SessionDep,
) -> dict[str, Any]:
    engine.require(principal, Permission.USER_CREATE)
    service = AdminPortalService(session)
    user = await service.create_user(
        actor=principal,
        email=payload.email,
        full_name=payload.full_name,
        role=payload.role,
        is_active=payload.is_active,
    )
    await session.commit()
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value if hasattr(user.role, "value") else str(user.role),
        "is_active": user.is_active,
        "institution_id": str(user.institution_id),
    }


@router.post("/users/{user_id}/role")
async def update_user_role(
    user_id: uuid.UUID,
    payload: UserRoleUpdateRequest,
    principal: AdminPrincipal,
    session: SessionDep,
) -> dict[str, Any]:
    engine.require(principal, Permission.ROLE_MANAGE)
    service = AdminPortalService(session)
    user = await service.update_user_role(
        actor=principal,
        target_user_id=user_id,
        new_role=payload.role,
    )
    await session.commit()
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value if hasattr(user.role, "value") else str(user.role),
        "is_active": user.is_active,
        "institution_id": str(user.institution_id),
    }


@router.post("/users/{user_id}/suspend")
async def suspend_user(
    user_id: uuid.UUID,
    payload: UserSuspendRequest,
    principal: AdminPrincipal,
    session: SessionDep,
) -> dict[str, Any]:
    engine.require(principal, Permission.USER_SUSPEND)
    service = AdminPortalService(session)
    user = await service.toggle_user_activation(
        actor=principal,
        target_user_id=user_id,
        suspend=payload.suspend,
    )
    await session.commit()
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value if hasattr(user.role, "value") else str(user.role),
        "is_active": user.is_active,
        "institution_id": str(user.institution_id),
    }


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: uuid.UUID,
    principal: AdminPrincipal,
    session: SessionDep,
) -> dict[str, Any]:
    engine.require(principal, Permission.USER_DELETE)
    service = AdminPortalService(session)
    await service.delete_user(
        actor=principal,
        target_user_id=user_id,
    )
    await session.commit()
    return {"deleted": True}


@router.get("/dashboards/overview")
async def get_dashboard_overview(
    principal: AdminPrincipal,
    session: SessionDep,
) -> dict[str, Any]:
    engine.require(principal, Permission.AUDIT_VIEW)
    service = AdminPortalService(session)
    return await service.get_dashboard_overview(principal)


@router.get("/dashboards/teachers")
async def get_teachers_dashboard(
    principal: AdminPrincipal,
    session: SessionDep,
) -> list[dict[str, Any]]:
    engine.require(principal, Permission.AUDIT_VIEW)
    service = AdminPortalService(session)
    return await service.get_teachers_dashboard(principal)


@router.get("/dashboards/subjects")
async def get_subjects_dashboard(
    principal: AdminPrincipal,
    session: SessionDep,
) -> list[dict[str, Any]]:
    engine.require(principal, Permission.AUDIT_VIEW)
    service = AdminPortalService(session)
    return await service.get_subjects_dashboard(principal)
