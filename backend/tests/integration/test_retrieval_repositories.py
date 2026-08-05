"""Dense/Sparse retrieval repository tests (brief §2, §3, §10).

Runs on SQLite via the Python similarity fallback — the ranking behaviour and,
crucially, the in-query governance predicate are identical to Postgres; only the
operator differs. The real pgvector operators are covered by the Postgres-only
suite.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from app.repositories.dense_retrieval import DenseRetrievalRepository
from app.repositories.sparse_retrieval import SparseRetrievalRepository
from app.retrieval.types import MetadataFilter, RetrievalFilterSpec

from tests.embedding_fixtures import fake_dense, fake_sparse
from tests.retrieval_fixtures import query_for, seed_indexed_document

pytestmark = pytest.mark.asyncio

TEXTS = [
    "Students must maintain 75% attendance in every course.",
    "Medical leave is exempt from the attendance requirement.",
    "The fee payment deadline is the tenth of each month.",
]


def _spec(institution_id, **md):
    return RetrievalFilterSpec(
        institution_id=institution_id,
        as_of=datetime(2027, 1, 1, tzinfo=UTC),
        metadata=MetadataFilter(**md),
    )


# --- dense ------------------------------------------------------------------


async def test_dense_ranks_the_matching_chunk_first(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    repo = DenseRetrievalRepository(db_session)

    q = fake_dense(query_for(chunks[2]))  # the fee chunk's own vector
    results = await repo.search(q, _spec(doc.institution_id), top_k=10)
    assert results[0][0].id == chunks[2].id
    assert results[0][1] == pytest.approx(1.0, abs=1e-6)  # cosine of identical vectors


async def test_dense_respects_top_k(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    repo = DenseRetrievalRepository(db_session)
    q = fake_dense(query_for(chunks[0]))
    assert len(await repo.search(q, _spec(doc.institution_id), top_k=2)) == 2


async def test_dense_threshold_drops_low_similarity(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    repo = DenseRetrievalRepository(db_session)
    q = fake_dense(query_for(chunks[0]))
    # A high threshold keeps only near-identical matches.
    results = await repo.search(q, _spec(doc.institution_id), top_k=10, threshold=0.999)
    assert [c.id for c, _ in results] == [chunks[0].id]


# --- sparse -----------------------------------------------------------------


async def test_sparse_ranks_the_matching_chunk_first(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    repo = SparseRetrievalRepository(db_session)
    q = fake_sparse(query_for(chunks[1]))
    results = await repo.search(q, _spec(doc.institution_id), top_k=10)
    assert results[0][0].id == chunks[1].id


async def test_sparse_empty_query_returns_nothing(db_session, admin_user) -> None:
    doc, *_ = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    repo = SparseRetrievalRepository(db_session)
    assert await repo.search({}, _spec(doc.institution_id), top_k=10) == []


# --- governance in-query ----------------------------------------------------


async def test_only_active_versions_are_searched(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(
        db_session, actor_id=admin_user.id, texts=TEXTS, publish=False  # stays draft
    )
    repo = DenseRetrievalRepository(db_session)
    q = fake_dense(query_for(chunks[0]))
    # Draft version → its chunks are never in the candidate set.
    assert await repo.search(q, _spec(doc.institution_id), top_k=10) == []


async def test_institution_isolation(db_session, admin_user) -> None:
    import uuid

    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    repo = DenseRetrievalRepository(db_session)
    q = fake_dense(query_for(chunks[0]))
    # A different institution sees none of this corpus.
    assert await repo.search(q, _spec(uuid.uuid4()), top_k=10) == []


async def test_effective_date_filters_future_versions(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(
        db_session,
        actor_id=admin_user.id,
        texts=TEXTS,
        effective_date=datetime(2030, 1, 1, tzinfo=UTC),  # takes effect in the future
    )
    repo = DenseRetrievalRepository(db_session)
    q = fake_dense(query_for(chunks[0]))
    spec = RetrievalFilterSpec(
        doc.institution_id, datetime(2026, 6, 1, tzinfo=UTC), MetadataFilter()
    )
    assert await repo.search(q, spec, top_k=10) == []


# --- metadata composition ---------------------------------------------------


async def test_metadata_filters_compose(db_session, admin_user) -> None:
    from app.models.enums import SourceType

    doc, _v, chunks = await seed_indexed_document(
        db_session,
        actor_id=admin_user.id,
        texts=TEXTS,
        department="Registrar",
        language="en",
        source_type=SourceType.POLICY,
    )
    repo = DenseRetrievalRepository(db_session)
    q = fake_dense(query_for(chunks[0]))

    match = _spec(doc.institution_id, department="Registrar", language="en")
    assert await repo.search(q, match, top_k=10)

    wrong_dept = _spec(doc.institution_id, department="Examinations")
    assert await repo.search(q, wrong_dept, top_k=10) == []

    wrong_type = _spec(doc.institution_id, document_type=SourceType.CIRCULAR)
    assert await repo.search(q, wrong_type, top_k=10) == []
