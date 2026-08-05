"""HybridRetrievalService tests (brief §1, §6, §7, §8, §20)."""

from __future__ import annotations

import uuid

import pytest
from app.core.config import get_settings
from app.retrieval.errors import BothLegsFailedError, InvalidRetrievalRequestError
from app.retrieval.types import MetadataFilter, RetrievalRequest
from app.services.hybrid_retrieval_service import HybridRetrievalService
from app.services.version_service import VersionService

from tests.retrieval_fixtures import FakeEmbeddingProvider, query_for, seed_indexed_document

pytestmark = pytest.mark.asyncio

TEXTS = [
    "Students must maintain 75% attendance in every course.",
    "Medical leave is exempt from the attendance requirement.",
    "The revaluation application window closes ten days after results.",
]


def _service(session, provider=None):
    return HybridRetrievalService(
        session, settings=get_settings(), provider=provider or FakeEmbeddingProvider()
    )


def _request(institution_id, query, **kw):
    return RetrievalRequest(query=query, institution_id=institution_id, **kw)


# --- happy path -------------------------------------------------------------


async def test_returns_ranked_governed_candidates(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session).retrieve(_request(doc.institution_id, query_for(chunks[0])))
    assert result.candidates
    assert result.candidates[0].chunk.id == chunks[0].id
    assert result.candidates[0].final_rank == 1
    assert not result.degraded


async def test_every_candidate_is_fully_explainable(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session).retrieve(_request(doc.institution_id, query_for(chunks[0])))
    top = result.candidates[0]
    assert top.rrf_score > 0
    assert top.dense_rank is not None  # matched dense
    assert top.governance is not None and top.governance.active
    assert top.governance.lifecycle_status == "active"
    assert "governance=active" in top.reason
    assert "matched" in top.reason
    assert top.source_legs  # at least one leg


async def test_candidate_limit_truncates(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session).retrieve(
        _request(doc.institution_id, query_for(chunks[0]), candidate_limit=1)
    )
    assert len(result.candidates) == 1


async def test_final_ranks_are_contiguous(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session).retrieve(_request(doc.institution_id, query_for(chunks[0])))
    assert [c.final_rank for c in result.candidates] == list(range(1, len(result.candidates) + 1))


async def test_reserved_filters_are_reported_not_applied(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session).retrieve(
        _request(
            doc.institution_id,
            query_for(chunks[0]),
            filters=MetadataFilter(campus="North", academic_year="2025-26"),
        )
    )
    assert set(result.reserved_filters_ignored) == {"campus", "academic_year"}


# --- governance: the supersede-invalidation case ----------------------------


async def test_superseded_version_chunks_disappear_from_retrieval(db_session, admin_user) -> None:
    """The load-bearing governance test. Retrieval is driven ENTIRELY by the live
    `document_versions` join, never the chunk's `lifecycle_status_at_ingest`
    snapshot — which here reads 'draft' (chunks are stamped at ingest, before
    publish). Despite that snapshot, the chunk is retrieved while its version is
    active, and vanishes the moment the version is superseded."""

    doc, v1, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    svc = _service(db_session)
    q = query_for(chunks[0])

    # Snapshot says 'draft', yet it is retrieved — because the LIVE version is active.
    from app.models.chunk import Chunk

    assert (await db_session.get(Chunk, chunks[0].id)).lifecycle_status_at_ingest.value == "draft"
    found = await svc.retrieve(_request(doc.institution_id, q))
    assert chunks[0].id in {c.chunk.id for c in found.candidates}

    # A new version of the SAME document replaces v1 → v1 becomes superseded.
    from tests.embedding_fixtures import make_chunk
    from tests.integration.helpers import make_version

    new_version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    db_session.add(make_chunk(document=doc, version=new_version, index=0, embedded=True))
    await db_session.flush()
    await VersionService(db_session).replace_version(
        actor_id=admin_user.id, document_id=doc.id, version_id=new_version.id
    )

    # v1 is now superseded, so retrieval (live join) must not surface its chunks.
    result = await svc.retrieve(_request(doc.institution_id, q))
    returned_ids = {c.chunk.id for c in result.candidates}
    assert chunks[0].id not in returned_ids
    assert chunks[1].id not in returned_ids


async def test_empty_query_rejected(db_session, admin_user) -> None:
    doc, *_ = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    with pytest.raises(InvalidRetrievalRequestError):
        await _service(db_session).retrieve(_request(doc.institution_id, "   "))


async def test_missing_institution_rejected(db_session, admin_user) -> None:
    await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    with pytest.raises(InvalidRetrievalRequestError):
        await _service(db_session).retrieve(_request(uuid.UUID(int=0), "attendance"))


async def test_no_results_is_not_an_error(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    # Query a different institution with a valid (nonzero) id → zero candidates.
    result = await _service(db_session).retrieve(_request(uuid.uuid4(), "anything"))
    assert result.candidates == []
    assert not result.degraded


# --- degradation (brief §20) ------------------------------------------------


async def test_degrades_when_sparse_leg_fails(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)

    class HalfBrokenProvider(FakeEmbeddingProvider):
        async def embed_batch(self, texts):
            results = await super().embed_batch(texts)
            # Return an empty sparse map so the sparse leg finds nothing, but the
            # dense leg still works — retrieval must degrade, not fail.
            return [type(r)(dense=r.dense, sparse={}, token_count=r.token_count) for r in results]

    result = await _service(db_session, HalfBrokenProvider()).retrieve(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    assert result.candidates  # dense-only results
    assert all(c.sparse_rank is None for c in result.candidates)


async def test_both_legs_failing_raises(db_session, admin_user, monkeypatch) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    service = _service(db_session)

    async def boom(*args, **kwargs):
        raise RuntimeError("db exploded")

    monkeypatch.setattr(service._dense, "retrieve", boom)  # noqa: SLF001
    monkeypatch.setattr(service._sparse, "retrieve", boom)  # noqa: SLF001
    with pytest.raises(BothLegsFailedError):
        await service.retrieve(_request(doc.institution_id, query_for(chunks[0])))


# --- caching (brief §16) ----------------------------------------------------


async def test_cache_hit_revalidates_governance(db_session, admin_user) -> None:
    settings = get_settings().model_copy(
        update={"retrieval": get_settings().retrieval.model_copy(update={"cache_enabled": True})}
    )
    doc, v1, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    provider = FakeEmbeddingProvider()
    service = HybridRetrievalService(db_session, settings=settings, provider=provider)
    q = query_for(chunks[0])
    req = _request(doc.institution_id, q)

    first = await service.retrieve(req)
    assert not first.cache_hit
    calls_after_first = provider.calls

    second = await service.retrieve(req)
    assert second.cache_hit
    assert provider.calls == calls_after_first  # no re-embed on cache hit
    assert second.candidates[0].chunk.id == chunks[0].id
    # Governance decision is still attached (re-validated live, not cached).
    assert second.candidates[0].governance.active
