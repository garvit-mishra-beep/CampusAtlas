"""IncrementalIndexService tests (brief §8) — skip, reuse, embed.

This is the service that keeps re-chunking and model upgrades cheap.
"""

from __future__ import annotations

import pytest
from app.repositories.embedding import EmbeddingRepository
from app.services.incremental_index_service import IncrementalIndexService

from tests.embedding_fixtures import make_chunk
from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


async def _seed(db_session, admin_user):
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    return doc, version


async def _plan(db_session, chunks, *, model="fake-model", version="1"):
    repo = EmbeddingRepository(db_session)
    await repo.flush()
    return await IncrementalIndexService(repo).plan(
        chunks, model=model, version=version, document_version_id="v"
    )


async def test_new_chunks_are_planned_for_embedding(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    chunks = [make_chunk(document=doc, version=version, index=i) for i in range(3)]
    db_session.add_all(chunks)

    plan = await _plan(db_session, chunks)
    assert len(plan.to_embed) == 3
    assert plan.skipped == [] and plan.reused == []
    assert plan.total == 3


async def test_already_indexed_chunks_are_skipped(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    chunks = [make_chunk(document=doc, version=version, index=i, embedded=True) for i in range(2)]
    db_session.add_all(chunks)

    plan = await _plan(db_session, chunks)
    assert len(plan.skipped) == 2
    assert plan.to_embed == []


async def test_changed_content_is_re_embedded(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    chunk = make_chunk(document=doc, version=version, index=0, embedded=True)
    db_session.add(chunk)
    chunk.content = "The clause was amended in 2026."

    plan = await _plan(db_session, [chunk])
    assert plan.to_embed == [chunk]


async def test_model_upgrade_makes_everything_stale(db_session, admin_user) -> None:
    """ADR-006's upgrade path: no backfill script, just a config change."""
    doc, version = await _seed(db_session, admin_user)
    chunks = [make_chunk(document=doc, version=version, index=i, embedded=True) for i in range(2)]
    db_session.add_all(chunks)

    plan = await _plan(db_session, chunks, model="bge-m4")
    assert len(plan.to_embed) == 2
    assert plan.skipped == []


async def test_version_bump_makes_everything_stale(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    chunks = [make_chunk(document=doc, version=version, index=0, embedded=True)]
    db_session.add_all(chunks)

    plan = await _plan(db_session, chunks, version="2")
    assert len(plan.to_embed) == 1


# --- reuse (the re-chunking case) -------------------------------------------


async def test_identical_text_reuses_an_existing_embedding(db_session, admin_user) -> None:
    """A new version whose text is unchanged must not be re-embedded.

    Within one version, `(document_version_id, content_hash)` is unique, so
    duplicate text cannot even exist. Reuse therefore matters *across* versions —
    which is exactly the re-chunk / replace path Phase 3C takes.
    """
    doc, v1 = await _seed(db_session, admin_user)
    v2 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)

    donor = make_chunk(document=doc, version=v1, index=0, embedded=True)
    db_session.add(donor)
    reborn = make_chunk(document=doc, version=v2, index=0, content=donor.content)
    db_session.add(reborn)

    plan = await _plan(db_session, [reborn])
    assert plan.reused == [reborn]
    assert plan.to_embed == []
    assert reborn.dense_embedding == donor.dense_embedding
    assert reborn.embedding_checksum == donor.embedding_checksum
    assert reborn.is_embedded


async def test_same_content_different_hierarchy_is_not_reused(db_session, admin_user) -> None:
    """Reuse keys on the embedded text, which includes the heading path — two
    chunks with equal bodies but different ancestry embed differently."""
    doc, v1 = await _seed(db_session, admin_user)
    v2 = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)

    donor = make_chunk(document=doc, version=v1, index=0, heading_path=["Chapter 1"], embedded=True)
    other = make_chunk(
        document=doc, version=v2, index=0, content=donor.content, heading_path=["Chapter 2"]
    )
    db_session.add_all([donor, other])

    plan = await _plan(db_session, [other])
    assert plan.to_embed == [other]
    assert plan.reused == []


async def test_reuse_never_donates_to_itself(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    chunk = make_chunk(document=doc, version=version, index=0, embedded=True)
    db_session.add(chunk)
    # Force staleness while leaving the checksum matching a donor lookup.
    chunk.embedding_version = "0"

    plan = await _plan(db_session, [chunk])
    assert plan.to_embed == [chunk]
