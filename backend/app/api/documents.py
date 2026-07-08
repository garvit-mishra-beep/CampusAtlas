"""Document upload and status endpoints — now authenticated.

Kept for backward compatibility with existing workers. All endpoints
now require a valid JWT, consistent with the canonical admin upload flow.
"""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile, status
from pydantic import BaseModel

from temporalio.client import Client

from app.core.auth import CurrentUser, get_current_user
from app.core.config import settings
from app.ingestion.workflows.document_ingestion import DocumentIngestionWorkflow

router = APIRouter()


class DocumentUploadResponse(BaseModel):
    document_id: str
    status: str


class DocumentStatusResponse(BaseModel):
    document_id: str
    status: str


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    department: Optional[str] = Form(None),
    tier_level: Optional[int] = Form(None),
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Upload a document and start ingestion workflow.

    Accepts PDF, DOCX, TXT files. Requires authentication.
    """
    # Validate file extension
    allowed_extensions = {".pdf", ".docx", ".txt"}
    if not file.filename or "." not in file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename",
        )
    file_ext = "." + file.filename.split(".")[-1].lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type: {file_ext}. Allowed: {allowed_extensions}",
        )

    # Read file content
    contents = await file.read()
    max_size = settings.MAX_UPLOAD_SIZE
    if len(contents) > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds {max_size} bytes",
        )

    # Generate document ID
    document_id = str(uuid.uuid4())

    # Prepare workflow input
    workflow_input = {
        "file_data": contents,
        "filename": file.filename,
        "department": department,
        "tier_level": tier_level,
        "uploaded_by": str(current_user.id),
    }

    # Connect to Temporal
    client: Client = await Client.connect(target_host=settings.TEMPORAL_HOST)

    # Start workflow
    try:
        await client.start_workflow(
            DocumentIngestionWorkflow.run,
            workflow_input,
            id=f"ingestion-{document_id}",
            task_queue="ingestion-tasks",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start ingestion workflow",
        ) from e

    return DocumentUploadResponse(document_id=document_id, status="processing")


@router.get("/{document_id}", response_model=DocumentStatusResponse)
async def get_document_status(
    document_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Get processing status of a document.
    """
    return DocumentStatusResponse(document_id=document_id, status="unknown")


__all__ = ["router"]
