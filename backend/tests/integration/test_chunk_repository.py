"""ChunkRepository tests (brief §14) — persistence and the governance filter.

The load-bearing test here is `test_superseded_version_chunks_never_retrieved`:
it proves that retrieval reads governance from `document_versions` (docs/04
§3.2), not from the chunk's own stale `lifecycle_status_at_ingest` snapshot.
"""

from __future__ import annotations

import uuid

import pytest
from app.models.chunk import Chunk
from app.models.enums import ChunkType, LifecycleStatus
from app.repositories.chunk import ChunkRepository
from app.services.version_service import VersionService

from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


def _chunk(document, version, index: int, *, content: str | None = None) -> Chunk:
    body = content or f"Institutional clause number {index} of the regulations."
    return Chunk(
        id=uuid.uuid4(),
        document_id=document.id,
        document_version_id=version.id,
        chunk_index=index,
        section_path="1",
        section_heading="Rules",
        parent_section=None,
        heading_path=["Rules"],
        chunk_type=ChunkType.PARAGRAPH,
        content=body,
        start_element=index,
        end_element=index,
        references_section=[],
        institution_id=document.institution_id,
        department=document.department,
        language=document.language,
        source_priority=document.priority_tier,
        effective_date=version.effective_date,
        lifecycle_status_at_ingest=version.lifecycle_status,
        char_count=len(body),
        token_estimate=max(1, len(body) // 4),
        content_hash=f"{index:064d}",
    )


async def test_add_list_and_count(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    repo = ChunkRepository(db_session)

    await repo.add_all([_chunk(doc, version, i) for i in range(3)])
    assert await repo.count_for_version(version.id) == 3
    assert [c.chunk_index for c in await repo.list_by_version(version.id)] == [0, 1, 2]


async def test_delete_for_version_replaces_corpus(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    repo = ChunkRepository(db_session)

    await repo.add_all([_chunk(doc, version, i) for i in range(3)])
    removed = await repo.delete_for_version(version.id)
    assert removed == 3
    assert await repo.count_for_version(version.id) == 0


async def test_keyset_page(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    repo = ChunkRepository(db_session)
    await repo.add_all([_chunk(doc, version, i) for i in range(5)])

    first = await repo.list_page_by_version(version.id, limit=2)
    assert [c.chunk_index for c in first] == [0, 1]
    second = await repo.list_page_by_version(version.id, limit=2, after_index=1)
    assert [c.chunk_index for c in second] == [2, 3]


async def test_get_children(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    repo = ChunkRepository(db_session)

    parent = _chunk(doc, version, 0)
    child = _chunk(doc, version, 1)
    child.parent_chunk_id = parent.id
    await repo.add_all([parent, child])

    children = await repo.get_children(parent.id)
    assert [c.id for c in children] == [child.id]


# --- governance -------------------------------------------------------------


async def test_draft_version_chunks_are_not_retrievable(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    repo = ChunkRepository(db_session)
    await repo.add_all([_chunk(doc, version, 0)])

    # Version is still `draft` — never in the candidate set (PRD §11).
    assert await repo.list_active_for_retrieval() == []


async def test_active_version_chunks_are_retrievable(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await VersionService(db_session).publish_version(
        actor_id=admin_user.id, document_id=doc.id, version_id=version.id
    )
    repo = ChunkRepository(db_session)
    await repo.add_all([_chunk(doc, version, 0)])

    assert len(await repo.list_active_for_retrieval()) == 1


async def test_superseded_version_chunks_never_retrieved(db_session, admin_user) -> None:
    """The stale-snapshot trap: chunks were written while the version was
    `active`, so `lifecycle_status_at_ingest` still says `active`. Retrieval must
    still exclude them, because it filters by joining `document_versions`."""

    doc = await make_document(db_session, actor_id=admin_user.id)
    service = VersionService(db_session)

    v1 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await service.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=v1.id)

    repo = ChunkRepository(db_session)
    await repo.add_all([_chunk(doc, v1, 0)])
    assert len(await repo.list_active_for_retrieval()) == 1

    # v2 replaces v1 → v1 becomes superseded, long after its chunks were written.
    v2 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await service.replace_version(actor_id=admin_user.id, document_id=doc.id, version_id=v2.id)

    stale = (await repo.list_by_version(v1.id))[0]
    assert stale.lifecycle_status_at_ingest is LifecycleStatus.ACTIVE  # snapshot is stale
    assert await repo.list_active_for_retrieval() == []  # …and correctly ignored
