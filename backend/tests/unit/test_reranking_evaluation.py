"""Reranking evaluation metrics + comparison harness (brief §18)."""

from __future__ import annotations

import uuid

import pytest
from app.reranking.evaluation import (
    RerankEvaluationCase,
    evaluate_reranking,
    precision_at_k,
    top_n_accuracy,
)

pytestmark = pytest.mark.asyncio

A, B, C, D = (uuid.uuid4() for _ in range(4))


def test_precision_at_k() -> None:
    assert precision_at_k([A, B, C], {A, C}, 3) == pytest.approx(2 / 3)
    assert precision_at_k([], {A}, 3) == 0.0
    assert precision_at_k([A], {A}, 0) == 0.0


def test_top_n_accuracy() -> None:
    assert top_n_accuracy([A, B], {A}, 1) == 1.0
    assert top_n_accuracy([B, A], {A}, 1) == 0.0
    assert top_n_accuracy([B, A], {A}, 3) == 1.0


async def test_reranking_improves_mrr_and_preserves_recall() -> None:
    # Baseline puts the relevant chunk (A) at rank 3; reranking lifts it to rank 1.
    baseline = {"q": [C, B, A]}
    reranked = {"q": [A, B, C]}
    cases = [RerankEvaluationCase(query="q", relevant_chunk_ids={A})]

    report = await evaluate_reranking(
        cases,
        lambda q: _return(baseline[q]),
        lambda q: _return(reranked[q]),
        k=3,
    )
    assert report.baseline_mrr == pytest.approx(1 / 3)
    assert report.reranked_mrr == pytest.approx(1.0)
    assert report.mrr_improvement == pytest.approx(1.0 - 1 / 3)
    assert report.recall_preserved  # A is in top-3 both times
    assert report.average_rank_improvement == pytest.approx(2.0)  # 3 → 1
    assert report.top1_accuracy == 1.0


async def test_promotion_and_demotion_accuracy() -> None:
    # A (relevant) promoted 3→1 = correct promotion; C (irrelevant) demoted 1→3
    # = correct demotion. B unchanged.
    cases = [RerankEvaluationCase(query="q", relevant_chunk_ids={A})]
    report = await evaluate_reranking(
        cases,
        lambda q: _return([C, B, A]),
        lambda q: _return([A, B, C]),
        k=3,
    )
    assert report.promotion_accuracy == 1.0
    assert report.demotion_accuracy == 1.0


async def test_governance_leak_fails_the_case() -> None:
    cases = [RerankEvaluationCase(query="q", relevant_chunk_ids={A}, forbidden_chunk_ids={D})]
    report = await evaluate_reranking(
        cases,
        lambda q: _return([A, D]),
        lambda q: _return([A, D]),  # D leaked
        k=5,
    )
    assert report.governance_accuracy == 0.0


async def _return(order: list[uuid.UUID]) -> list[uuid.UUID]:
    return order
