"""Repository-layer tests (against in-memory SQLite)."""

from __future__ import annotations

import uuid

import pytest
from app.models.enums import LifecycleStatus, UserRole
from app.models.user import User
from app.repositories.document import DocumentRepository
from app.repositories.document_version import DocumentVersionRepository
from app.repositories.user import UserRepository

from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


async def test_user_repository_get_by_id_and_email(db_session) -> None:
    repo = UserRepository(db_session)
    user = await repo.add(
        User(email="a@uni.edu", full_name="A", role=UserRole.ADMIN, is_active=True)
    )
    assert (await repo.get_by_id(user.id)).email == "a@uni.edu"
    assert (await repo.get_by_email("a@uni.edu")).id == user.id
    assert await repo.get_by_id(uuid.uuid4()) is None


async def test_max_version_number_and_active_lookup(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    versions = DocumentVersionRepository(db_session)

    assert await versions.get_max_version_number(doc.id) == 0
    assert await versions.get_active_version(doc.id) is None

    v1 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    v2 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    assert v1.version_number == 1
    assert v2.version_number == 2
    assert await versions.get_max_version_number(doc.id) == 2

    listed = await versions.list_by_document(doc.id)
    assert [v.version_number for v in listed] == [1, 2]


async def test_document_cursor_pagination(db_session, admin_user) -> None:
    for i in range(5):
        await make_document(db_session, actor_id=admin_user.id, title=f"Doc {i}")

    repo = DocumentRepository(db_session)
    page1 = await repo.list_page(limit=2)
    assert len(page1.items) == 2
    assert page1.next_cursor is not None

    page2 = await repo.list_page(limit=2, cursor=page1.next_cursor)
    assert len(page2.items) == 2
    # No overlap between pages.
    ids1 = {d.id for d in page1.items}
    ids2 = {d.id for d in page2.items}
    assert ids1.isdisjoint(ids2)

    page3 = await repo.list_page(limit=2, cursor=page2.next_cursor)
    assert len(page3.items) == 1
    assert page3.next_cursor is None


async def test_active_version_reflects_status(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    version.lifecycle_status = LifecycleStatus.ACTIVE
    await db_session.flush()
    active = await DocumentVersionRepository(db_session).get_active_version(doc.id)
    assert active is not None
    assert active.id == version.id
