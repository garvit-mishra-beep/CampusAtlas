"""Governance flow tests — the heart of Phase 2 (brief §4, §5, §12)."""

from __future__ import annotations

import uuid

import pytest
from app.core.exceptions import ConflictError, IllegalTransitionError, NotFoundError
from app.models.enums import AuditAction, LifecycleStatus
from app.repositories.audit import AuditRepository
from app.repositories.document_version import DocumentVersionRepository
from app.services.version_service import VersionService

from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


async def test_new_version_is_draft_and_not_retrievable(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    assert version.lifecycle_status is LifecycleStatus.DRAFT
    assert version.is_retrievable is False  # draft never retrievable (PRD §11)
    assert version.publication_date is None


async def test_publish_activates_and_sets_publication_date(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)

    published = await VersionService(db_session).publish_version(
        actor_id=admin_user.id, document_id=doc.id, version_id=version.id
    )
    assert published.lifecycle_status is LifecycleStatus.ACTIVE
    assert published.is_retrievable is True
    assert published.publication_date is not None


async def test_cannot_activate_two_versions_via_publish(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    svc = VersionService(db_session)
    v1 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    v2 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)

    await svc.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)
    with pytest.raises(ConflictError):
        await svc.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=v2.id)

    # Only one active version remains.
    active = await DocumentVersionRepository(db_session).get_active_version(doc.id)
    assert active.id == v1.id


async def test_replace_supersedes_previous_active(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    svc = VersionService(db_session)
    v1 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await svc.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)

    v2 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    replaced = await svc.replace_version(
        actor_id=admin_user.id, document_id=doc.id, version_id=v2.id
    )

    await db_session.refresh(v1)
    assert replaced.lifecycle_status is LifecycleStatus.ACTIVE
    assert v1.lifecycle_status is LifecycleStatus.SUPERSEDED
    assert v1.superseded_by == v2.id
    # Exactly one active version, and it is v2.
    active = await DocumentVersionRepository(db_session).get_active_version(doc.id)
    assert active.id == v2.id


async def test_replace_without_active_is_conflict(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    v1 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    with pytest.raises(ConflictError):
        await VersionService(db_session).replace_version(
            actor_id=admin_user.id, document_id=doc.id, version_id=v1.id
        )


async def test_retire_active_moves_to_retired(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    svc = VersionService(db_session)
    v1 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await svc.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)

    retired = await svc.retire_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)
    assert retired.lifecycle_status is LifecycleStatus.RETIRED
    assert await DocumentVersionRepository(db_session).get_active_version(doc.id) is None


async def test_cannot_retire_a_draft(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    v1 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    with pytest.raises(IllegalTransitionError):
        await VersionService(db_session).retire_version(
            actor_id=admin_user.id, document_id=doc.id, version_id=v1.id
        )


async def test_retired_version_cannot_become_active(db_session, admin_user) -> None:
    """brief §12: retired cannot become active — no documented reactivation."""
    doc = await make_document(db_session, actor_id=admin_user.id)
    svc = VersionService(db_session)
    v1 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await svc.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)
    await svc.retire_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)

    with pytest.raises(IllegalTransitionError):
        await svc.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)
    with pytest.raises(IllegalTransitionError):
        await svc.replace_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)


async def test_superseded_version_cannot_become_active(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    svc = VersionService(db_session)
    v1 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await svc.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)
    v2 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await svc.replace_version(actor_id=admin_user.id, document_id=doc.id, version_id=v2.id)

    # v1 is now superseded (terminal) — cannot be republished.
    with pytest.raises(IllegalTransitionError):
        await svc.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)


async def test_version_lookup_scoped_to_document(db_session, admin_user) -> None:
    doc_a = await make_document(db_session, actor_id=admin_user.id, title="A")
    doc_b = await make_document(db_session, actor_id=admin_user.id, title="B")
    v_a = await make_version(db_session, actor_id=admin_user.id, document_id=doc_a.id)
    # Same version id, wrong document → not found.
    with pytest.raises(NotFoundError):
        await VersionService(db_session).get_version(doc_b.id, v_a.id)


async def test_audit_trail_records_every_governance_action(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    svc = VersionService(db_session)
    v1 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await svc.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)
    v2 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await svc.replace_version(actor_id=admin_user.id, document_id=doc.id, version_id=v2.id)

    entries = await AuditRepository(db_session).list_page(limit=100)
    actions = [e.action for e in entries.items]
    # document_created, version_created x2, version_published (v1),
    # version_superseded (v1) + version_published (v2) from replace.
    assert actions.count(AuditAction.DOCUMENT_CREATED) == 1
    assert actions.count(AuditAction.VERSION_CREATED) == 2
    assert actions.count(AuditAction.VERSION_PUBLISHED) == 2
    assert actions.count(AuditAction.VERSION_SUPERSEDED) == 1


async def test_create_version_for_missing_document(db_session, admin_user) -> None:
    with pytest.raises(NotFoundError):
        await make_version(db_session, actor_id=admin_user.id, document_id=uuid.uuid4())
