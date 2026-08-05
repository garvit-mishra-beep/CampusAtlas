"""Service-layer input DTOs.

Plain dataclasses the API maps its validated Pydantic models into, so the
service/domain layer never imports from the API layer (Clean Architecture:
dependencies point inward).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from app.models.enums import SourceType


@dataclass(frozen=True, slots=True)
class DocumentCreateInput:
    title: str
    source_type: SourceType
    priority_tier: int
    institution_id: uuid.UUID
    language: str
    department: str | None = None


@dataclass(frozen=True, slots=True)
class VersionCreateInput:
    effective_date: datetime
    file_path: str
    original_filename: str
    mime_type: str
    checksum: str
    file_size: int


@dataclass(frozen=True, slots=True)
class NewDocumentUploadInput:
    """POST /api/v1/documents/upload — creates a Document + its first draft
    DocumentVersion in one step."""

    title: str
    source_type: SourceType
    priority_tier: int
    institution_id: uuid.UUID
    language: str
    effective_date: datetime
    department_id: uuid.UUID | None = None
    semester_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    department: str | None = None


@dataclass(frozen=True, slots=True)
class ExistingDocumentUploadInput:
    """POST /api/v1/documents/{document_id}/upload — a new draft
    DocumentVersion on an already-existing Document."""

    effective_date: datetime
