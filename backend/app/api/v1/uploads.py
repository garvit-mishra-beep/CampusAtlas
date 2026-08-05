"""Upload status/listing/delete endpoints (`/api/v1/uploads`) — brief §1, §13.

An "upload" is a draft-or-later DocumentVersion (docs/04 has no separate
`uploads` table — see app.services.upload_document_service). This router is a
dedicated, upload-shaped view over that same table: status polling, a flat
admin listing across all documents, and deletion of a draft that was never
published. `GET /api/v1/documents/{id}/versions` (app.api.v1.documents)
remains the governance-shaped, per-document view of the same rows.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Header, Query, status

from app.api.v1.dependencies import AdminActor
from app.api.v1.schemas import (
    ChunkResponse,
    PaginatedChunks,
    PaginatedUploads,
    StructureResponse,
    UploadResponse,
)
from app.core.dependencies import ArqDep, SessionDep, SettingsDep, StorageDep
from app.core.exceptions import ForbiddenError, NotFoundError
from app.iam.auth_provider import get_auth_provider
from app.iam.permissions import Permission
from app.iam.policy import engine
from app.models.enums import AuditAction, AuditTargetType
from app.repositories.audit import AuditRepository
from app.repositories.chunk import ChunkRepository
from app.repositories.document_structure import DocumentStructureRepository
from app.repositories.document_version import DocumentVersionRepository
from app.services.document_service import DocumentService
from app.services.upload_document_service import UploadDocumentService

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.get("", response_model=PaginatedUploads)
async def list_uploads(
    _actor: AdminActor,
    session: SessionDep,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    cursor: str | None = None,
) -> PaginatedUploads:
    page = await DocumentVersionRepository(session).list_uploads_page(limit=limit, cursor=cursor)
    return PaginatedUploads(
        items=[UploadResponse.from_version(v) for v in page.items],
        next_cursor=page.next_cursor,
    )


@router.get("/{version_id}", response_model=UploadResponse)
async def get_upload(
    version_id: uuid.UUID, _actor: AdminActor, session: SessionDep
) -> UploadResponse:
    version = await DocumentVersionRepository(session).get_by_id(version_id)
    if version is None:
        raise NotFoundError(f"Upload {version_id} not found.")
    return UploadResponse.from_version(version)


@router.get("/{version_id}/structure", response_model=StructureResponse)
async def get_upload_structure(
    version_id: uuid.UUID, _actor: AdminActor, session: SessionDep
) -> StructureResponse:
    """The normalized parse result for a version (Phase 3B, brief §7). 404 until
    the ingestion worker has produced it (processing_status == parsed)."""

    structure = await DocumentStructureRepository(session).get_by_version_id(version_id)
    if structure is None:
        raise NotFoundError(
            f"No parsed structure for upload {version_id} "
            "(it may still be processing or have failed)."
        )
    return StructureResponse.model_validate(structure)


@router.get("/{version_id}/chunks", response_model=PaginatedChunks)
async def get_upload_chunks(
    version_id: uuid.UUID,
    _actor: AdminActor,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    after_index: Annotated[int | None, Query(ge=0)] = None,
) -> PaginatedChunks:
    """The corpus produced for a version (Phase 3C), ordered by `chunk_index`.

    Exists so the generated corpus can be reviewed by hand before Phase 4 builds
    embeddings on top of it — chunking mistakes are far cheaper to fix now.
    Empty until the ingestion worker reaches `ready_for_embedding`.
    """

    chunks = await ChunkRepository(session).list_page_by_version(
        version_id, limit=limit, after_index=after_index
    )
    next_index = chunks[-1].chunk_index if len(chunks) == limit else None
    return PaginatedChunks(
        items=[ChunkResponse.model_validate(chunk) for chunk in chunks],
        next_index=next_index,
    )


@router.delete("/{version_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_upload(
    version_id: uuid.UUID,
    session: SessionDep,
    storage: StorageDep,
    arq: ArqDep,
    settings: SettingsDep,
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
) -> None:
    """Deletes a draft upload only — anything that ever became `active` is
    governance history, not a mistake to undo (docs/04 §3.1)."""

    # 1. Authenticate manually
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

    version = await DocumentVersionRepository(session).get_by_id(version_id)
    if version is None:
        raise NotFoundError(f"Upload {version_id} not found.")

    document = await DocumentService(session).get_document(version.document_id)

    # 2. Check delete permissions with scoping
    try:
        engine.require(
            principal,
            Permission.DOCUMENT_DELETE,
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
                "reason": "unauthorized_deletion",
                "error": str(exc),
                "document_id": str(version.document_id),
            },
        )
        await session.commit()
        raise

    service = UploadDocumentService(
        session, storage_client=storage, arq_pool=arq, settings=settings
    )
    await service.delete_upload(
        document_id=version.document_id, version_id=version_id, actor_id=principal.user_id
    )


@router.get("/my-assignments")
async def get_my_assignments(
    session: SessionDep,
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
) -> dict[str, Any]:
    if not x_actor_id:
        from app.core.exceptions import UnauthorizedError

        raise UnauthorizedError("Missing X-Actor-Id header.")
    try:
        actor_id = uuid.UUID(x_actor_id)
    except ValueError as exc:
        from app.core.exceptions import UnauthorizedError

        raise UnauthorizedError("X-Actor-Id is not a valid UUID.") from exc

    from sqlalchemy import select

    from app.models.academic import Subject, TeacherAssignment

    stmt = (
        select(TeacherAssignment, Subject)
        .join(Subject, TeacherAssignment.subject_id == Subject.id)
        .where(
            TeacherAssignment.teacher_id == actor_id,
            TeacherAssignment.active.is_(True),
        )
    )
    result = await session.execute(stmt)
    rows = result.all()
    return {
        "assignments": [
            {
                "id": str(ta.id),
                "subject_id": str(ta.subject_id),
                "subject_code": sub.subject_code,
                "subject_name": sub.subject_name,
                "institution_id": str(ta.institution_id),
            }
            for ta, sub in rows
        ]
    }


@router.get("/my-drafts")
async def get_my_drafts(
    session: SessionDep,
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
) -> dict[str, Any]:
    if not x_actor_id:
        from app.core.exceptions import UnauthorizedError

        raise UnauthorizedError("Missing X-Actor-Id header.")
    try:
        actor_id = uuid.UUID(x_actor_id)
    except ValueError as exc:
        from app.core.exceptions import UnauthorizedError

        raise UnauthorizedError("X-Actor-Id is not a valid UUID.") from exc

    from sqlalchemy import select

    from app.models.document import Document
    from app.models.document_version import DocumentVersion

    stmt = (
        select(DocumentVersion, Document)
        .join(Document, DocumentVersion.document_id == Document.id)
        .where(
            DocumentVersion.uploaded_by == actor_id,
        )
        .order_by(DocumentVersion.created_at.desc())
    )
    result = await session.execute(stmt)
    rows = result.all()
    return {
        "drafts": [
            {
                "id": str(v.id),
                "document_id": str(v.document_id),
                "title": doc.title,
                "original_filename": v.original_filename,
                "mime_type": v.mime_type,
                "file_size": v.file_size,
                "lifecycle_status": v.lifecycle_status.value,
                "processing_status": v.processing_status.value,
                "processing_error": v.processing_error,
                "created_at": v.created_at.isoformat(),
            }
            for v, doc in rows
        ]
    }
