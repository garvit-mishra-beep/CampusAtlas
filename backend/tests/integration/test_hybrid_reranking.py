"""HybridRerankingService — reorder, fall back, preserve governance (brief §8,§10,§21)."""

from __future__ import annotations

import uuid

import pytest
from app.reranking.provider import RerankPair
from app.reranking.types import RerankRequest
from app.retrieval.types import RetrievalRequest
from app.services.hybrid_reranking_service import HybridRerankingService
from app.services.version_service import VersionService

from tests.embedding_fixtures import FakeEmbeddingProvider
from tests.reranking_fixtures import FakeCrossEncoderProvider, reranking_settings
from tests.retrieval_fixtures import query_for, seed_indexed_document

pytestmark = pytest.mark.asyncio

TEXTS = [
    "Students must maintain 75% attendance in every course.",
    "Medical leave is exempt from the attendance requirement.",
    "The revaluation application window closes ten days after results.",
]


def _service(session, *, reranker=None, settings=None):
    return HybridRerankingService(
        session,
        settings=settings or reranking_settings(),
        embedding_provider=FakeEmbeddingProvider(),
        reranker_provider=reranker or FakeCrossEncoderProvider(),
    )


def _request(institution_id, query, **kw):
    return RerankRequest(
        retrieval=RetrievalRequest(query=query, institution_id=institution_id), **kw
    )


class _ReverseProvider(FakeCrossEncoderProvider):
    """Scores ascending by position, so sorting desc reverses the input order —
    a deterministic way to prove the reranker, not retrieval, controls the order."""

    async def score_batch(self, pairs: list[RerankPair]) -> list[float]:
        self.calls += 1
        return [float(i) for i in range(len(pairs))]


# --- happy path -------------------------------------------------------------


async def test_reranks_and_marks_result(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session).rerank(_request(doc.institution_id, query_for(chunks[0])))
    assert result.reranked is True
    assert result.fallback_reason is None
    assert result.candidates
    assert result.candidates[0].chunk.id == chunks[0].id  # best token overlap
    assert [c.final_rank for c in result.candidates] == list(range(1, len(result.candidates) + 1))


async def test_every_candidate_is_fully_explainable(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session).rerank(_request(doc.institution_id, query_for(chunks[0])))
    top = result.candidates[0]
    assert 0.0 <= top.cross_encoder_score <= 1.0
    assert 0.0 <= top.confidence <= 1.0
    assert top.original_rank >= 1
    assert top.final_rank == 1
    assert top.rank_change == top.original_rank - top.final_rank
    assert "cross-encoder" in top.reason
    assert top.candidate.governance is not None and top.candidate.governance.active


async def test_reranker_controls_final_order(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session, reranker=_ReverseProvider()).rerank(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    retrieval_order = [c.chunk.id for c in result.retrieval.candidates]
    reranked_order = [c.chunk.id for c in result.candidates]
    assert result.reranked is True
    # The reverse provider inverts the retrieval order: retrieval's last is now first.
    assert reranked_order[0] == retrieval_order[-1]


async def test_top_k_limits_output(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session, settings=reranking_settings(top_k=1)).rerank(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    assert len(result.candidates) == 1


async def test_diversity_enabled_still_reranks_and_preserves_recall(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session, settings=reranking_settings(diversity_enabled=True)).rerank(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    assert result.reranked is True
    assert result.candidates
    assert chunks[0].id in {c.chunk.id for c in result.candidates}  # recall preserved


async def test_recall_is_preserved(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session).rerank(_request(doc.institution_id, query_for(chunks[0])))
    # The chunk retrieval judged most relevant survives reranking.
    assert chunks[0].id in {c.chunk.id for c in result.candidates}


# --- fallback (brief §21, rule #6) ------------------------------------------


async def test_disabled_falls_back_to_hybrid_order(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    settings = reranking_settings()
    settings = settings.model_copy(
        update={"reranking": settings.reranking.model_copy(update={"enabled": False})}
    )
    result = await _service(db_session, settings=settings).rerank(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    assert result.reranked is False
    assert result.fallback_reason == "reranking_disabled"
    assert result.candidates  # hybrid ordering, unchanged
    assert all(c.cross_encoder_score == 0.0 for c in result.candidates)


async def test_model_unavailable_falls_back(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session, reranker=FakeCrossEncoderProvider(unavailable=True)).rerank(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    assert result.reranked is False
    assert result.fallback_reason == "ModelUnavailableError"
    assert result.candidates


async def test_inference_failure_falls_back(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    result = await _service(db_session, reranker=FakeCrossEncoderProvider(fail=True)).rerank(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    assert result.reranked is False
    assert result.fallback_reason == "BatchInferenceError"
    assert result.candidates


async def test_timeout_falls_back(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    settings = reranking_settings(timeout_ms=5)
    result = await _service(
        db_session, reranker=FakeCrossEncoderProvider(delay_s=0.05), settings=settings
    ).rerank(_request(doc.institution_id, query_for(chunks[0])))
    assert result.reranked is False
    assert result.fallback_reason == "RerankTimeoutError"


async def test_no_candidates_falls_back(db_session, admin_user) -> None:
    await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    # A different institution → retrieval returns nothing to rerank.
    result = await _service(db_session).rerank(_request(uuid.uuid4(), "anything"))
    assert result.reranked is False
    assert result.fallback_reason == "no_candidates"
    assert result.candidates == []


# --- governance -------------------------------------------------------------


async def test_superseded_chunks_never_reach_reranking(db_session, admin_user) -> None:
    """Governance holds through the reranker: once a version is superseded, its
    chunks are gone before reranking even sees them (retrieval gates them)."""
    doc, _v1, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    svc = _service(db_session)
    q = query_for(chunks[0])

    first = await svc.rerank(_request(doc.institution_id, q))
    assert chunks[0].id in {c.chunk.id for c in first.candidates}

    from tests.embedding_fixtures import make_chunk
    from tests.integration.helpers import make_version

    new_version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    db_session.add(make_chunk(document=doc, version=new_version, index=0, embedded=True))
    await db_session.flush()
    await VersionService(db_session).replace_version(
        actor_id=admin_user.id, document_id=doc.id, version_id=new_version.id
    )

    result = await svc.rerank(_request(doc.institution_id, q))
    returned = {c.chunk.id for c in result.candidates}
    assert chunks[0].id not in returned
    assert chunks[1].id not in returned
