"""Pydantic v2 request/response schemas for the governance + upload API.

Validation happens here so invalid requests are rejected before reaching the
service/DB: UUIDs, dates, tier ranges, required metadata. File-content
validation (extension/MIME/magic-bytes/size/filename safety) happens in
app.services.validate_document_service, since it needs the actual file bytes,
not just request shape. Lifecycle-*transition* validity is enforced in the
service (app.governance.lifecycle), since it depends on current DB state.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.audit_log import AuditLog
from app.models.enums import (
    AuditAction,
    ChunkType,
    LifecycleStatus,
    ProcessingStatus,
    SourceType,
)

_LANGUAGE_PATTERN = r"^[a-z]{2}$"  # ISO 639-1


def _strip_and_require(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("must not be blank")
    return stripped


# --- requests ----------------------------------------------------------------


class DocumentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, Field(min_length=1, max_length=512)]
    source_type: SourceType
    priority_tier: Annotated[int, Field(ge=1, le=5)]
    institution_id: uuid.UUID
    language: Annotated[str, Field(pattern=_LANGUAGE_PATTERN)] = "en"
    department: Annotated[str, Field(min_length=1, max_length=255)] | None = None

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        return _strip_and_require(value)


class NewDocumentUploadForm(BaseModel):
    """Multipart form fields for `POST /api/v1/documents/upload` (alongside
    the `file` part). Creates a Document + its first draft DocumentVersion."""

    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, Field(min_length=1, max_length=512)]
    source_type: SourceType
    priority_tier: Annotated[int, Field(ge=1, le=5)]
    institution_id: uuid.UUID
    department_id: uuid.UUID | None = None
    semester_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    effective_date: datetime
    language: Annotated[str, Field(pattern=_LANGUAGE_PATTERN)] = "en"
    department: Annotated[str, Field(min_length=1, max_length=255)] | None = None

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        return _strip_and_require(value)


class ExistingDocumentUploadForm(BaseModel):
    """Multipart form fields for `POST /api/v1/documents/{document_id}/upload`
    — a new draft DocumentVersion on an already-existing Document."""

    model_config = ConfigDict(extra="forbid")

    effective_date: datetime


# --- responses -----------------------------------------------------------------


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_type: SourceType
    priority_tier: int
    institution_id: uuid.UUID
    department: str | None
    language: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class VersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    version_number: int
    lifecycle_status: LifecycleStatus
    processing_status: ProcessingStatus
    effective_date: datetime
    publication_date: datetime | None
    original_filename: str
    mime_type: str
    checksum: str
    file_size: int
    superseded_by: uuid.UUID | None
    uploaded_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    # Deliberately no `file_path` — that is the internal object-storage key
    # and is never exposed to API clients (Phase 3A brief §4, §12).


class UploadResponse(BaseModel):
    """Response for the upload pipeline (brief §12): an "upload" is a draft
    DocumentVersion, so `id` and `version_id` are intentionally the same
    value — both are present because the brief lists them as separate
    fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    version_id: uuid.UUID
    version_number: int
    lifecycle_status: LifecycleStatus
    processing_status: ProcessingStatus
    # Failure reason when processing_status is FAILED (brief §16). Null otherwise.
    processing_error: str | None
    checksum: str
    original_filename: str
    file_size: int
    mime_type: str
    created_at: datetime  # upload timestamp

    @classmethod
    def from_version(cls, version: Any) -> UploadResponse:
        return cls(
            id=version.id,
            document_id=version.document_id,
            version_id=version.id,
            version_number=version.version_number,
            lifecycle_status=version.lifecycle_status,
            processing_status=version.processing_status,
            processing_error=version.processing_error,
            checksum=version.checksum,
            original_filename=version.original_filename,
            file_size=version.file_size,
            mime_type=version.mime_type,
            created_at=version.created_at,
        )


class AuditResponse(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID
    action: AuditAction
    target_id: uuid.UUID
    metadata: dict[str, Any]
    created_at: datetime

    @classmethod
    def from_model(cls, entry: AuditLog) -> AuditResponse:
        # Built explicitly because the DB column is `metadata` (a name reserved
        # on the ORM class, exposed there as `event_metadata`).
        return cls(
            id=entry.id,
            actor_id=entry.actor_id,
            action=entry.action,
            target_id=entry.target_id,
            metadata=entry.event_metadata,
            created_at=entry.created_at,
        )


class PaginatedDocuments(BaseModel):
    items: list[DocumentResponse]
    next_cursor: str | None = None


class PaginatedAudit(BaseModel):
    items: list[AuditResponse]
    next_cursor: str | None = None


class PaginatedUploads(BaseModel):
    items: list[UploadResponse]
    next_cursor: str | None = None


class StructureResponse(BaseModel):
    """The persisted normalized parse result of a version (Phase 3B, brief §7).

    Metadata (document_metadata) is returned separately from the body (content)
    exactly as it is stored (brief §5). `content` is the serialized
    `NormalizedDocument` body: pages + the hierarchical section tree.
    """

    model_config = ConfigDict(from_attributes=True)

    document_version_id: uuid.UUID
    schema_version: int
    parser_name: str
    parser_version: str
    ocr_used: bool
    page_count: int
    section_count: int
    table_count: int
    heading_count: int
    paragraph_count: int
    parse_duration_ms: int | None
    normalize_duration_ms: int | None
    document_metadata: dict[str, Any]
    content: dict[str, Any]
    created_at: datetime


class ChunkResponse(BaseModel):
    """One corpus chunk (Phase 3C). Exposed so the corpus can be reviewed by hand
    before embeddings are built — the highest-leverage quality check available."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    document_version_id: uuid.UUID
    chunk_index: int
    parent_chunk_id: uuid.UUID | None
    section_path: str
    section_heading: str | None
    parent_section: str | None
    heading_path: list[str]
    chunk_type: ChunkType
    content: str
    structured_content: dict[str, Any] | None
    start_element: int
    end_element: int
    page_start: int | None
    page_end: int | None
    references_section: list[str]
    language: str
    source_priority: int
    effective_date: datetime
    char_count: int
    token_estimate: int
    content_hash: str
    created_at: datetime


class PaginatedChunks(BaseModel):
    items: list[ChunkResponse]
    next_index: int | None = None
