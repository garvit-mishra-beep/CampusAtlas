"""Document business service.

Business rules live here; persistence lives in repositories (docs/03 §5). Every
governance action writes an audit record in the same transaction (the request's
session is committed once, atomically, by the `get_session` dependency).
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.document import Document
from app.models.enums import AuditAction, AuditTargetType
from app.repositories.audit import AuditRepository
from app.repositories.document import DocumentRepository
from app.repositories.document_version import DocumentVersionRepository
from app.repositories.pagination import Page
from app.services.inputs import DocumentCreateInput


class DocumentService:
    def __init__(self, session: AsyncSession) -> None:
        self._documents = DocumentRepository(session)
        self._versions = DocumentVersionRepository(session)
        self._audit = AuditRepository(session)

    async def create_document(self, *, actor_id: uuid.UUID, data: DocumentCreateInput) -> Document:
        """Create a new logical document and record the governance action."""

        from datetime import UTC, datetime

        document = Document(
            title=data.title,
            source_type=data.source_type,
            priority_tier=data.priority_tier,
            institution_id=data.institution_id,
            department=data.department,
            language=data.language,
            created_by=actor_id,
            uploaded_by=actor_id,
            uploaded_by_role="admin",
            ownership_timestamp=datetime.now(UTC),
        )
        await self._documents.add(document)
        await self._audit.record(
            actor_id=actor_id,
            action=AuditAction.DOCUMENT_CREATED,
            target_id=document.id,
            target_type=AuditTargetType.DOCUMENT,
            metadata={"title": data.title, "source_type": data.source_type.value},
        )
        return document

    async def get_document(self, document_id: uuid.UUID) -> Document:
        document = await self._documents.get_by_id(document_id)
        if document is None:
            raise NotFoundError(f"Document {document_id} not found.")
        return document

    async def list_documents(
        self, *, limit: int | None = None, cursor: str | None = None
    ) -> Page[Document]:
        return await self._documents.list_page(limit=limit, cursor=cursor)
