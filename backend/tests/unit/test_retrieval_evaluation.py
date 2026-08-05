"""Retrieval evaluation harness tests (brief §17)."""

from __future__ import annotations

import uuid

import pytest
from app.retrieval.evaluation import (
    EvaluationCase,
    evaluate,
    hit_rate_at_k,
    ndcg_at_k,
    recall_at_k,
    reciprocal_rank,
)

A = uuid.UUID(int=1)
B = uuid.UUID(int=2)
C = uuid.UUID(int=3)

pytestmark = pytest.mark.asyncio


def test_recall_at_k() -> None:
    assert recall_at_k([A, B, C], {A, C}, 1) == 0.5  # only A in top-1
    assert recall_at_k([A, B, C], {A, C}, 3) == 1.0
    assert recall_at_k([B], set(), 5) == 1.0  # no relevant docs → vacuously 1


def test_hit_rate() -> None:
    assert hit_rate_at_k([A, B], {C}, 2) == 0.0
    assert hit_rate_at_k([A, B], {B}, 2) == 1.0


def test_reciprocal_rank() -> None:
    assert reciprocal_rank([A, B, C], {C}) == pytest.approx(1 / 3)
    assert reciprocal_rank([A, B], {C}) == 0.0


def test_ndcg_rewards_higher_placement() -> None:
    top = ndcg_at_k([A, B, C], {A}, 3)
    bottom = ndcg_at_k([B, C, A], {A}, 3)
    assert top == 1.0
    assert bottom < top


async def test_evaluate_aggregates_over_cases() -> None:
    # attendance: relevant A returned at rank 2; fees: relevant C at rank 1.
    corpus = {"attendance": [B, A], "fees": [C, A]}

    async def retrieve(query: str) -> list[uuid.UUID]:
        return corpus[query]

    cases = [
        EvaluationCase(query="attendance", relevant_chunk_ids={A}),
        EvaluationCase(query="fees", relevant_chunk_ids={C}),
    ]
    report = await evaluate(cases, retrieve)
    assert report.cases == 2
    assert report.recall_at_1 == pytest.approx(0.5)  # attendance@1 miss, fees@1 hit
    assert report.mrr == pytest.approx((0.5 + 1.0) / 2)  # ranks 2 and 1
    assert report.recall_at_5 == pytest.approx(1.0)
    assert report.governance_accuracy == 1.0


async def test_evaluate_flags_a_governance_leak() -> None:
    async def retrieve(query: str) -> list[uuid.UUID]:
        return [A, B]  # B is forbidden (e.g. a superseded chunk)

    cases = [
        EvaluationCase(query="q", relevant_chunk_ids={A}, forbidden_chunk_ids={B}),
    ]
    report = await evaluate(cases, retrieve)
    assert report.governance_accuracy == 0.0


async def test_evaluate_empty_case_set() -> None:
    async def retrieve(query: str) -> list[uuid.UUID]:  # pragma: no cover
        return []

    report = await evaluate([], retrieve)
    assert report.cases == 0
    assert report.governance_accuracy == 1.0
