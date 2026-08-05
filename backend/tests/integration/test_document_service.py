"""DocumentService tests."""

from __future__ import annotations

import uuid

import pytest
from app.core.exceptions import NotFoundError
from app.models.enums import AuditAction, SourceType
from app.repositories.audit import AuditRepository
from app.services.document_service import DocumentService

from tests.integration.helpers import make_document

pytestmark = pytest.mark.asyncio


async def test_create_document_sets_fields_and_owner(db_session, admin_user) -> None:
    doc = await make_document(
        db_session,
        actor_id=admin_user.id,
        title="Academic Regulations",
        source_type=SourceType.REGULATION,
        priority_tier=1,
    )
    assert doc.id is not None
    assert doc.title == "Academic Regulations"
    assert doc.source_type is SourceType.REGULATION
    assert doc.priority_tier == 1
    assert doc.created_by == admin_user.id


async def test_create_document_writes_audit(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    entries = await AuditRepository(db_session).list_for_target(doc.id)
    assert len(entries) == 1
    assert entries[0].action is AuditAction.DOCUMENT_CREATED
    assert entries[0].actor_id == admin_user.id
    assert entries[0].event_metadata["target_type"] == "document"


async def test_get_document_not_found(db_session) -> None:
    with pytest.raises(NotFoundError):
        await DocumentService(db_session).get_document(uuid.uuid4())


async def test_list_documents_pagination(db_session, admin_user) -> None:
    for i in range(3):
        await make_document(db_session, actor_id=admin_user.id, title=f"D{i}")
    page = await DocumentService(db_session).list_documents(limit=2)
    assert len(page.items) == 2
    assert page.next_cursor is not None
