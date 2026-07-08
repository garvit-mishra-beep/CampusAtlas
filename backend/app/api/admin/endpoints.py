"""Admin endpoints — upload, list, status, delete, re-index, stats.

All endpoints are gated by require_role("admin") at the router level
(applied in router.py). Each handler is responsible for validating its
own inputs and writing the corresponding audit log row.
"""

import hashlib
import logging
import re
import time
import uuid
from pathlib import Path
from typing import Optional
from uuid import UUID

import magic as python_magic
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from qdrant_client import QdrantClient
from qdrant_client.http import models as qdrant_models
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client as TemporalClient

from app.api.admin.schemas import (
    CorpusStatsResponse,
    DocumentListItem,
    DocumentListResponse,
    IngestionStatusResponse,
    UploadResponse,
)
from app.core.auth import CurrentUser, get_current_user, require_role
from app.core.config import settings
from app.core.metrics import documents_uploaded_total
from app.db.models import AuditLog, DocumentStatus
from app.db.repositories.document_repo import DocumentRepository
from app.db.session import get_async_db
from app.ingestion.workflows.document_ingestion import DocumentIngestionWorkflow


logger = logging.getLogger(__name__)

router = APIRouter()


# === Helpers ===

ALLOWED_MIME = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
}
# python-magic reports the actual on-disk content type. Word documents are
# stored as zips, so we map them separately.
MIME_FAMILY = {
    "application/pdf": "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "application/zip",
    "text/plain": "text/plain",
}

_SAFE_FILENAME = re.compile(r"[^A-Za-z0-9._-]+")


def _sanitize_filename(name: str) -> str:
    """Strip path traversal, keep extension. Returns the basename only."""
    name = name.replace("\\", "/").split("/")[-1]
    if ".." in name or name.startswith("."):
        raise HTTPException(status_code=400, detail="Invalid filename")
    if not name or len(name) > 255:
        raise HTTPException(status_code=400, detail="Invalid filename")
    return name


async def _validate_upload(file: UploadFile, tier_level: int) -> bytes:
    if tier_level not in (1, 2, 3):
        raise HTTPException(status_code=400, detail="tier_level must be 1, 2, or 3")
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}",
        )

    contents = await file.read()
    if len(contents) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {settings.MAX_UPLOAD_SIZE // (1024 * 1024)} MB limit",
        )
    if not contents:
        raise HTTPException(status_code=400, detail="Empty file")

    # Magic-byte check — reject mismatched content (e.g. EXE renamed to .pdf)
    actual_mime = python_magic.from_buffer(contents, mime=True)
    expected_mime = MIME_FAMILY.get(file.content_type)
    if expected_mime is None or actual_mime != expected_mime:
        raise HTTPException(
            status_code=400,
            detail=(
                f"File content does not match declared type. "
                f"Declared: {file.content_type}, actual: {actual_mime}"
            ),
        )
    return contents


def _save_to_storage(contents: bytes, filename: str) -> str:
    """Save to a local disk folder. V1 storage layer is a flat file tree."""
    base = Path("./storage/uploads")
    base.mkdir(parents=True, exist_ok=True)
    # Tag the filename with a UUID prefix to avoid collisions
    safe = _SAFE_FILENAME.sub("_", filename)
    path = base / f"{uuid.uuid4()}_{safe}"
    path.write_bytes(contents)
    return str(path)


async def _get_temporal_client() -> TemporalClient:
    return await TemporalClient.connect(target_host=settings.TEMPORAL_HOST)


def _get_qdrant() -> QdrantClient:
    return QdrantClient(
        url=settings.QDRANT_URL,
        api_key=settings.QDRANT_API_KEY,
    )


async def _write_audit(
    db: AsyncSession,
    *,
    actor_id: UUID,
    action: str,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    payload: Optional[dict] = None,
) -> None:
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            payload=payload,
        )
    )
    await db.flush()


# === Endpoints ===

@router.post(
    "/documents/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(
    file: UploadFile = File(...),
    tier_level: int = Form(...),
    department: str = Form(...),
    current_user: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_async_db),
):
    """Validate, persist, and start an ingestion workflow.

    Returns 202 with the new document_id. The actual indexing happens
    asynchronously — poll /admin/documents/{id}/status to track progress.
    """
    safe_name = _sanitize_filename(file.filename or "")
    contents = await _validate_upload(file, tier_level)

    checksum = hashlib.sha256(contents).hexdigest()
    storage_path = _save_to_storage(contents, safe_name)

    repo = DocumentRepository(db)
    doc = await repo.create(
        filename=safe_name,
        checksum=checksum,
        file_size=len(contents),
        tier_level=tier_level,
        department=department,
        uploaded_by=current_user.id,
        storage_path=storage_path,
    )

    documents_uploaded_total.inc()

    await _write_audit(
        db,
        actor_id=current_user.id,
        action="document_uploaded",
        target_type="document",
        target_id=str(doc.id),
        payload={"filename": safe_name, "tier_level": tier_level, "department": department},
    )
    await db.commit()

    # Start the Temporal workflow
    workflow_id = f"ingest-{doc.id}"
    try:
        client = await _get_temporal_client()
        await client.start_workflow(
            DocumentIngestionWorkflow.run,
            {
                "document_id": str(doc.id),
                "file_data": contents,
                "filename": safe_name,
                "department": department,
                "tier_level": tier_level,
                "uploaded_by": str(current_user.id),
                "storage_path": storage_path,
                "checksum": checksum,
            },
            id=workflow_id,
            task_queue=settings.TEMPORAL_TASK_QUEUE,
        )
    except Exception as exc:
        # Mark failed so the UI surfaces the error rather than seeing a stuck
        # 'pending' row.
        await repo.update_status(
            doc.id,
            DocumentStatus.FAILED,
            error_message=f"Failed to start ingestion workflow: {exc}",
        )
        logger.exception("Failed to start Temporal workflow for %s", doc.id)
        raise HTTPException(
            status_code=500,
            detail="Failed to start ingestion workflow",
        ) from exc

    return UploadResponse(
        document_id=str(doc.id),
        job_id=workflow_id,
        status="pending",
    )


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    department: Optional[str] = None,
    tier_level: Optional[int] = None,
    status_filter: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
    _admin: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_async_db),
):
    if page < 1 or page_size < 1 or page_size > 200:
        raise HTTPException(status_code=400, detail="Invalid pagination")
    parsed_status: Optional[DocumentStatus] = None
    if status_filter:
        try:
            parsed_status = DocumentStatus(status_filter)
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"status must be one of {[s.value for s in DocumentStatus]}",
            ) from exc

    repo = DocumentRepository(db)
    items, total = await repo.list(
        department=department,
        tier_level=tier_level,
        status=parsed_status,
        page=page,
        page_size=page_size,
    )
    return DocumentListResponse(
        items=[
            DocumentListItem(
                document_id=str(d.id),
                document_name=d.filename,
                tier_level=d.tier_level,
                department=d.department,
                status=d.status.value if isinstance(d.status, DocumentStatus) else str(d.status),
                chunk_count=d.chunk_count,
                file_size=d.file_size,
                uploaded_at=d.created_at,
                indexed_at=d.indexed_at,
            )
            for d in items
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/documents/{document_id}/status", response_model=IngestionStatusResponse)
async def get_ingestion_status(
    document_id: UUID,
    _admin: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_async_db),
):
    repo = DocumentRepository(db)
    doc = await repo.get(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return IngestionStatusResponse(
        document_id=str(doc.id),
        document_name=doc.filename,
        status=doc.status.value if isinstance(doc.status, DocumentStatus) else str(doc.status),
        progress_message=doc.progress_message,
        error_message=doc.error_message,
        chunk_count=doc.chunk_count,
        indexed_at=doc.indexed_at,
        department=doc.department,
        tier_level=doc.tier_level,
        file_size=doc.file_size,
    )


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    current_user: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_async_db),
):
    repo = DocumentRepository(db)
    doc = await repo.get(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    # 1. Delete from Qdrant — best-effort; if it fails we keep the Postgres row
    #    so the admin can retry. Qdrant is the system of record for vectors.
    try:
        qdrant = _get_qdrant()
        qdrant.delete(
            collection_name=doc.department or "default",
            points_selector=qdrant_models.FilterSelector(
                filter=qdrant_models.Filter(
                    must=[
                        qdrant_models.FieldCondition(
                            key="document_id",
                            match=qdrant_models.MatchValue(value=str(doc.id)),
                        )
                    ]
                )
            ),
        )
    except Exception as exc:
        logger.exception("Qdrant delete failed for %s", doc.id)
        raise HTTPException(
            status_code=502,
            detail=f"Qdrant delete failed: {exc}",
        ) from exc

    # 2. Audit log (before Postgres delete)
    await _write_audit(
        db,
        actor_id=current_user.id,
        action="document_deleted",
        target_type="document",
        target_id=str(doc.id),
        payload={"filename": doc.filename, "department": doc.department, "tier_level": doc.tier_level},
    )

    # 3. Delete from Postgres
    await repo.delete(doc.id)

    # 4. Best-effort file removal
    if doc.storage_path:
        try:
            Path(doc.storage_path).unlink(missing_ok=True)
        except Exception:
            logger.warning("Failed to remove file at %s", doc.storage_path)

    return None


@router.post(
    "/documents/{document_id}/reindex",
    response_model=UploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def reindex_document(
    document_id: UUID,
    current_user: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_async_db),
):
    repo = DocumentRepository(db)
    doc = await repo.get(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if not doc.storage_path or not Path(doc.storage_path).exists():
        raise HTTPException(
            status_code=409,
            detail="Source file no longer exists; re-upload is required",
        )

    # Reset to pending
    await repo.update_status(
        doc.id,
        DocumentStatus.PENDING,
        progress_message="Re-indexing",
        error_message=None,
    )

    # Re-emit the workflow. Use a fresh workflow id so Temporal treats it as
    # a new execution.
    workflow_id = f"ingest-{doc.id}-{int(time.time())}"
    try:
        client = await _get_temporal_client()
        await client.start_workflow(
            DocumentIngestionWorkflow.run,
            {
                "document_id": str(doc.id),
                "storage_path": doc.storage_path,
                "filename": doc.filename,
                "department": doc.department,
                "tier_level": doc.tier_level,
                "uploaded_by": str(current_user.id),
                "reindex": True,
            },
            id=workflow_id,
            task_queue=settings.TEMPORAL_TASK_QUEUE,
        )
    except Exception as exc:
        await repo.update_status(
            doc.id,
            DocumentStatus.FAILED,
            error_message=f"Failed to start re-index: {exc}",
        )
        raise HTTPException(status_code=500, detail="Failed to start re-index") from exc

    await _write_audit(
        db,
        actor_id=current_user.id,
        action="document_reindexed",
        target_type="document",
        target_id=str(doc.id),
    )
    await db.commit()

    return UploadResponse(
        document_id=str(doc.id),
        job_id=workflow_id,
        status="pending",
    )


@router.get("/corpus/stats", response_model=CorpusStatsResponse)
async def corpus_stats(
    _admin: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_async_db),
):
    repo = DocumentRepository(db)
    stats = await repo.get_stats()

    # Total chunks requires a Qdrant round-trip; if Qdrant is down we still
    # return what we know from Postgres rather than 500ing.
    total_chunks = 0
    try:
        qdrant = _get_qdrant()
        collections = qdrant.get_collections().collections
        for c in collections:
            try:
                info = qdrant.get_collection(c.name)
                total_chunks += info.vectors_count or 0
            except Exception:
                continue
    except Exception:
        logger.warning("Could not fetch Qdrant collection stats")

    return CorpusStatsResponse(
        total_documents=stats.total,
        by_tier={str(k): v for k, v in stats.by_tier.items()},
        by_department=stats.by_department,
        by_status=stats.by_status,
        total_chunks=total_chunks,
        last_ingestion=stats.last_indexed_at,
        failed_count=stats.failed_count,
    )
