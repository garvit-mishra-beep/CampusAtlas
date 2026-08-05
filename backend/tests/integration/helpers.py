"""Test helpers for building documents/versions through the service layer."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.enums import SourceType
from app.services.document_service import DocumentService
from app.services.inputs import DocumentCreateInput, VersionCreateInput
from app.services.version_service import VersionService
from sqlalchemy.ext.asyncio import AsyncSession

PDF_MIME = "application/pdf"
SAMPLE_CHECKSUM = "a" * 64


async def make_document(session: AsyncSession, *, actor_id: uuid.UUID, **overrides) -> Document:
    data = DocumentCreateInput(
        title=overrides.get("title", "Attendance Policy"),
        source_type=overrides.get("source_type", SourceType.POLICY),
        priority_tier=overrides.get("priority_tier", 2),
        institution_id=overrides.get("institution_id", uuid.uuid4()),
        language=overrides.get("language", "en"),
        department=overrides.get("department"),
    )
    return await DocumentService(session).create_document(actor_id=actor_id, data=data)


async def make_version(
    session: AsyncSession, *, actor_id: uuid.UUID, document_id: uuid.UUID, **overrides
) -> DocumentVersion:
    data = VersionCreateInput(
        effective_date=overrides.get("effective_date", datetime(2026, 1, 1, tzinfo=UTC)),
        file_path=overrides.get("file_path", "documents/policy.pdf"),
        original_filename=overrides.get("original_filename", "policy.pdf"),
        mime_type=overrides.get("mime_type", PDF_MIME),
        checksum=overrides.get("checksum", SAMPLE_CHECKSUM),
        file_size=overrides.get("file_size", 12_345),
    )
    return await VersionService(session).create_version(
        actor_id=actor_id, document_id=document_id, data=data
    )
