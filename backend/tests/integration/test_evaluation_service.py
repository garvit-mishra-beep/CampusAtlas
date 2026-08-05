"""EvaluationService — run the pipeline, gate, persist, regress (brief §1, §15, §17)."""

from __future__ import annotations

import pytest
from app.core.config import get_settings
from app.evaluation.golden import GoldenDataset
from app.evaluation.types import EvaluationScope, GoldenCase
from app.repositories.evaluation import EvaluationRepository
from app.services.evaluation_service import EvaluationService

from tests.embedding_fixtures import FakeEmbeddingProvider
from tests.generation_fixtures import FakeLLMProvider
from tests.reranking_fixtures import FakeCrossEncoderProvider
from tests.retrieval_fixtures import query_for, seed_indexed_document

pytestmark = pytest.mark.asyncio

TEXTS = [
    "Students must maintain 75% attendance in every course.",
    "Medical leave is exempt from the attendance requirement.",
]


async def _seed(session_factory, admin_user):
    async with session_factory() as session:
        doc, _v, chunks = await seed_indexed_document(session, actor_id=admin_user.id, texts=TEXTS)
        await session.commit()
    return doc, chunks


def _service(session, session_factory, *, llm=None):
    return EvaluationService(
        session,
        session_factory,
        settings=get_settings(),
        embedding_provider=FakeEmbeddingProvider(),
        reranker_provider=FakeCrossEncoderProvider(),
        llm_provider=llm,
    )


def _dataset(chunks, *, forbidden=False):
    case = GoldenCase(
        id="c1",
        query=query_for(chunks[0]),
        category="attendance",
        language="en",
        should_answer=True,
        relevant_chunk_ids=[str(chunks[0].id)],
        forbidden_chunk_ids=[str(chunks[0].id)] if forbidden else [],
    )
    return GoldenDataset(name="t", version="1", cases=[case])


async def test_context_run_passes_and_persists(session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    async with session_factory() as session:
        outcome = await _service(session, session_factory).run(
            _dataset(chunks),
            institution_id=doc.institution_id,
            scope=EvaluationScope.CONTEXT,
            build_label="test",
            compare_baseline=False,
        )
        await session.commit()

    assert outcome.gate.passed
    assert outcome.report.governance_accuracy == 1.0
    assert outcome.report.retrieval["recall_at_1"] == 1.0

    async with session_factory() as session:
        stored = await EvaluationRepository(session).get(outcome.run.id)
    assert stored is not None
    assert stored.passed
    assert stored.report_hash


async def test_full_run_with_generation_passes(session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    async with session_factory() as session:
        outcome = await _service(session, session_factory, llm=FakeLLMProvider()).run(
            _dataset(chunks),
            institution_id=doc.institution_id,
            scope=EvaluationScope.FULL,
            build_label="test",
            compare_baseline=False,
        )
        await session.commit()
    assert outcome.gate.passed
    assert outcome.report.hallucination_rate == 0.0
    assert outcome.report.citation_accuracy == 1.0


async def test_governance_leak_fails_the_gate(session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    async with session_factory() as session:
        outcome = await _service(session, session_factory).run(
            _dataset(chunks, forbidden=True),
            institution_id=doc.institution_id,
            scope=EvaluationScope.CONTEXT,
            build_label="test",
            compare_baseline=False,
        )
        await session.commit()
    assert not outcome.gate.passed
    assert "governance_accuracy" in outcome.gate.failures


async def test_second_run_compares_against_baseline(session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    async with session_factory() as session:
        await _service(session, session_factory).run(
            _dataset(chunks),
            institution_id=doc.institution_id,
            scope=EvaluationScope.CONTEXT,
            build_label="branch-x",
            compare_baseline=False,
        )
        await session.commit()
    async with session_factory() as session:
        outcome = await _service(session, session_factory).run(
            _dataset(chunks),
            institution_id=doc.institution_id,
            scope=EvaluationScope.CONTEXT,
            build_label="branch-x",
            compare_baseline=True,
        )
        await session.commit()
    assert outcome.regression is not None
    assert not outcome.regression.regressed  # identical run → no regression
    assert outcome.gate.passed
