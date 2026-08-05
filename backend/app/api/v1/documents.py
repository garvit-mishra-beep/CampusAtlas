"""Document & version governance endpoints (`/api/v1/documents`).

Thin handlers (docs/03 §3, §5): validate input, resolve the actor, delegate to a
service, format the response. No SQLAlchemy, no business rules here. Write
endpoints require the admin role; reads require any active actor.

Routes refine docs/03 §10's *indicative* document-level paths to version-scoped
paths (`.../versions/{version_id}/publish`) to remove ambiguity about which
version a transition targets when a document has several.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, Header, Query, UploadFile, status

from app.api.v1.dependencies import AdminActor, CurrentActor
from app.api.v1.schemas import (
    DocumentCreateRequest,
    DocumentResponse,
    ExistingDocumentUploadForm,
    NewDocumentUploadForm,
    PaginatedDocuments,
    UploadResponse,
    VersionResponse,
)
from app.core.dependencies import ArqDep, SessionDep, SettingsDep, StorageDep
from app.core.exceptions import ForbiddenError
from app.iam.auth_provider import get_auth_provider
from app.iam.permissions import Permission
from app.iam.policy import engine
from app.iam.principal import Principal
from app.models.enums import AuditAction, AuditTargetType, SourceType
from app.repositories.audit import AuditRepository
from app.services.document_service import DocumentService
from app.services.inputs import (
    DocumentCreateInput,
    ExistingDocumentUploadInput,
    NewDocumentUploadInput,
)
from app.services.upload_document_service import UploadDocumentService
from app.services.version_service import VersionService

router = APIRouter(prefix="/documents", tags=["documents"])


# --- documents -------------------------------------------------------------


@router.post("", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_document(
    payload: DocumentCreateRequest, actor: AdminActor, session: SessionDep
) -> DocumentResponse:
    document = await DocumentService(session).create_document(
        actor_id=actor.id,
        data=DocumentCreateInput(
            title=payload.title,
            source_type=payload.source_type,
            priority_tier=payload.priority_tier,
            institution_id=payload.institution_id,
            language=payload.language,
            department=payload.department,
        ),
    )
    return DocumentResponse.model_validate(document)


@router.get("", response_model=PaginatedDocuments)
async def list_documents(
    _actor: CurrentActor,
    session: SessionDep,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    cursor: str | None = None,
) -> PaginatedDocuments:
    page = await DocumentService(session).list_documents(limit=limit, cursor=cursor)
    return PaginatedDocuments(
        items=[DocumentResponse.model_validate(d) for d in page.items],
        next_cursor=page.next_cursor,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: uuid.UUID, _actor: CurrentActor, session: SessionDep
) -> DocumentResponse:
    document = await DocumentService(session).get_document(document_id)
    return DocumentResponse.model_validate(document)


# --- upload ------------------------------------------------------------------


# --- upload ------------------------------------------------------------------


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_new_document(
    session: SessionDep,
    storage: StorageDep,
    arq: ArqDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form()],
    source_type: Annotated[SourceType, Form()],
    priority_tier: Annotated[int, Form()],
    institution_id: Annotated[uuid.UUID, Form()],
    effective_date: Annotated[datetime, Form()],
    department_id: Annotated[uuid.UUID | None, Form()] = None,
    semester_id: Annotated[uuid.UUID | None, Form()] = None,
    subject_id: Annotated[uuid.UUID | None, Form()] = None,
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
    language: Annotated[str, Form()] = "en",
    department: Annotated[str | None, Form()] = None,
) -> UploadResponse:
    """Creates a new Document and its first draft DocumentVersion from an uploaded file."""

    # 1. Authenticate manually so we can audit failures
    try:
        principal = await get_auth_provider().authenticate(session, actor_id=x_actor_id)
    except Exception as exc:
        audit = AuditRepository(session)
        await audit.record(
            actor_id=None,
            action=AuditAction.UPLOAD_UNAUTHORIZED,
            target_id=uuid.UUID("00000000-0000-0000-0000-000000000000"),
            target_type=AuditTargetType.DOCUMENT,
            metadata={
                "reason": "authentication_failed",
                "error": str(exc),
                "x_actor_id": x_actor_id,
            },
        )
        await session.commit()
        raise

    # 2. Check document upload permissions with scoping
    try:
        engine.require(
            principal,
            Permission.DOCUMENT_UPLOAD,
            subject_id=subject_id,
            institution_id=institution_id,
        )
    except ForbiddenError as exc:
        audit = AuditRepository(session)
        await audit.record(
            actor_id=principal.user_id,
            action=AuditAction.UPLOAD_UNAUTHORIZED,
            target_id=uuid.UUID("00000000-0000-0000-0000-000000000000"),
            target_type=AuditTargetType.DOCUMENT,
            metadata={
                "reason": "unauthorized_upload",
                "error": str(exc),
                "subject_id": str(subject_id),
                "institution_id": str(institution_id),
            },
        )
        await session.commit()
        raise

    form = NewDocumentUploadForm(
        title=title,
        source_type=source_type,
        priority_tier=priority_tier,
        institution_id=institution_id,
        department_id=department_id,
        semester_id=semester_id,
        subject_id=subject_id,
        effective_date=effective_date,
        language=language,
        department=department,
    )
    service = UploadDocumentService(
        session, storage_client=storage, arq_pool=arq, settings=settings
    )
    version = await service.upload_new_document(
        principal=principal,
        file=file,
        data=NewDocumentUploadInput(
            title=form.title,
            source_type=form.source_type,
            priority_tier=form.priority_tier,
            institution_id=form.institution_id,
            department_id=form.department_id,
            semester_id=form.semester_id,
            subject_id=form.subject_id,
            language=form.language,
            department=form.department,
            effective_date=form.effective_date,
        ),
    )
    return UploadResponse.from_version(version)


@router.post(
    "/{document_id}/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED
)
async def upload_new_version(
    document_id: uuid.UUID,
    session: SessionDep,
    storage: StorageDep,
    arq: ArqDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File()],
    effective_date: Annotated[datetime, Form()],
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
) -> UploadResponse:
    """Adds a new draft DocumentVersion to an existing Document."""

    # 1. Authenticate manually
    try:
        principal = await get_auth_provider().authenticate(session, actor_id=x_actor_id)
    except Exception as exc:
        audit = AuditRepository(session)
        await audit.record(
            actor_id=None,
            action=AuditAction.UPLOAD_UNAUTHORIZED,
            target_id=document_id,
            target_type=AuditTargetType.DOCUMENT,
            metadata={
                "reason": "authentication_failed",
                "error": str(exc),
                "x_actor_id": x_actor_id,
            },
        )
        await session.commit()
        raise

    document = await DocumentService(session).get_document(document_id)

    # 2. Check permission for replace/versioning
    try:
        engine.require(
            principal,
            Permission.DOCUMENT_REPLACE,
            subject_id=document.subject_id,
            institution_id=document.institution_id,
            owner_id=document.uploaded_by,
        )
    except ForbiddenError as exc:
        audit = AuditRepository(session)
        await audit.record(
            actor_id=principal.user_id,
            action=AuditAction.UPLOAD_UNAUTHORIZED,
            target_id=document_id,
            target_type=AuditTargetType.DOCUMENT,
            metadata={
                "reason": "unauthorized_replacement",
                "error": str(exc),
                "document_id": str(document_id),
            },
        )
        await session.commit()
        raise

    form = ExistingDocumentUploadForm(effective_date=effective_date)
    service = UploadDocumentService(
        session, storage_client=storage, arq_pool=arq, settings=settings
    )
    version = await service.upload_new_version(
        principal=principal,
        document_id=document_id,
        file=file,
        data=ExistingDocumentUploadInput(effective_date=form.effective_date),
    )
    return UploadResponse.from_version(version)


# --- versions --------------------------------------------------------------


@router.get("/{document_id}/versions", response_model=list[VersionResponse])
async def list_versions(
    document_id: uuid.UUID, _actor: CurrentActor, session: SessionDep
) -> list[VersionResponse]:
    versions = await VersionService(session).list_versions(document_id)
    return [VersionResponse.model_validate(v) for v in versions]


@router.get("/{document_id}/versions/{version_id}", response_model=VersionResponse)
async def get_version(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    _actor: CurrentActor,
    session: SessionDep,
) -> VersionResponse:
    version = await VersionService(session).get_version(document_id, version_id)
    return VersionResponse.model_validate(version)


@router.post("/{document_id}/versions/{version_id}/publish", response_model=VersionResponse)
async def publish_version(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    session: SessionDep,
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
) -> VersionResponse:
    try:
        principal = await get_auth_provider().authenticate(session, actor_id=x_actor_id)
    except Exception as exc:
        audit = AuditRepository(session)
        await audit.record(
            actor_id=None,
            action=AuditAction.UPLOAD_UNAUTHORIZED,
            target_id=version_id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={
                "reason": "authentication_failed",
                "error": str(exc),
                "x_actor_id": x_actor_id,
            },
        )
        await session.commit()
        raise

    document = await DocumentService(session).get_document(document_id)

    try:
        engine.require(
            principal,
            Permission.UPLOAD_APPROVE,
            subject_id=document.subject_id,
            institution_id=document.institution_id,
        )
    except ForbiddenError as exc:
        audit = AuditRepository(session)
        await audit.record(
            actor_id=principal.user_id,
            action=AuditAction.UPLOAD_UNAUTHORIZED,
            target_id=version_id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={
                "reason": "unauthorized_publish",
                "error": str(exc),
                "document_id": str(document_id),
            },
        )
        await session.commit()
        raise

    version = await VersionService(session).publish_version(
        actor_id=principal.user_id, document_id=document_id, version_id=version_id
    )
    return VersionResponse.model_validate(version)


@router.post("/{document_id}/versions/{version_id}/replace", response_model=VersionResponse)
async def replace_version(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    session: SessionDep,
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
) -> VersionResponse:
    try:
        principal = await get_auth_provider().authenticate(session, actor_id=x_actor_id)
    except Exception as exc:
        audit = AuditRepository(session)
        await audit.record(
            actor_id=None,
            action=AuditAction.UPLOAD_UNAUTHORIZED,
            target_id=version_id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={
                "reason": "authentication_failed",
                "error": str(exc),
                "x_actor_id": x_actor_id,
            },
        )
        await session.commit()
        raise

    document = await DocumentService(session).get_document(document_id)

    try:
        engine.require(
            principal,
            Permission.DOCUMENT_REPLACE,
            subject_id=document.subject_id,
            institution_id=document.institution_id,
            owner_id=document.uploaded_by,
        )
    except ForbiddenError as exc:
        audit = AuditRepository(session)
        await audit.record(
            actor_id=principal.user_id,
            action=AuditAction.UPLOAD_UNAUTHORIZED,
            target_id=version_id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={
                "reason": "unauthorized_replacement",
                "error": str(exc),
                "document_id": str(document_id),
            },
        )
        await session.commit()
        raise

    version = await VersionService(session).replace_version(
        actor_id=principal.user_id, document_id=document_id, version_id=version_id
    )
    return VersionResponse.model_validate(version)


@router.post("/{document_id}/versions/{version_id}/retire", response_model=VersionResponse)
async def retire_version(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    session: SessionDep,
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
) -> VersionResponse:
    try:
        principal = await get_auth_provider().authenticate(session, actor_id=x_actor_id)
    except Exception as exc:
        audit = AuditRepository(session)
        await audit.record(
            actor_id=None,
            action=AuditAction.UPLOAD_UNAUTHORIZED,
            target_id=version_id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={
                "reason": "authentication_failed",
                "error": str(exc),
                "x_actor_id": x_actor_id,
            },
        )
        await session.commit()
        raise

    document = await DocumentService(session).get_document(document_id)

    try:
        engine.require(
            principal,
            Permission.CORPUS_MANAGE,
            subject_id=document.subject_id,
            institution_id=document.institution_id,
        )
    except ForbiddenError as exc:
        audit = AuditRepository(session)
        await audit.record(
            actor_id=principal.user_id,
            action=AuditAction.UPLOAD_UNAUTHORIZED,
            target_id=version_id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={
                "reason": "unauthorized_retire",
                "error": str(exc),
                "document_id": str(document_id),
            },
        )
        await session.commit()
        raise

    version = await VersionService(session).retire_version(
        actor_id=principal.user_id, document_id=document_id, version_id=version_id
    )
    return VersionResponse.model_validate(version)
