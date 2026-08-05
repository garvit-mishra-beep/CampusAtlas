"""Benchmark harness: latency percentiles + improvement % (brief §19)."""

from __future__ import annotations

import uuid

import pytest
from app.reranking.benchmark import benchmark_reranking, latency_stats
from app.reranking.evaluation import RerankEvaluationCase

pytestmark = pytest.mark.asyncio

A, B, C = (uuid.uuid4() for _ in range(3))


def test_latency_stats_percentiles() -> None:
    stats = latency_stats([float(x) for x in range(1, 101)])  # 1..100
    assert stats.samples == 100
    assert stats.p50_ms == pytest.approx(50.0, abs=1.0)
    assert stats.p95_ms == pytest.approx(95.0, abs=1.0)
    assert stats.max_ms == 100.0


def test_latency_stats_empty() -> None:
    stats = latency_stats([])
    assert stats.samples == 0
    assert stats.p95_ms == 0.0


async def test_benchmark_reports_improvement_percent() -> None:
    cases = [RerankEvaluationCase(query="q", relevant_chunk_ids={A})]
    report = await benchmark_reranking(
        cases,
        lambda q: _return([C, B, A]),  # baseline: relevant at rank 3
        lambda q: _return([A, B, C]),  # reranked: relevant at rank 1
        k=3,
    )
    assert report.quality.reranked_mrr > report.quality.baseline_mrr
    assert report.mrr_improvement_pct > 0.0
    assert report.baseline_latency.samples == 1
    assert report.combined_latency.samples == 1


async def _return(order: list[uuid.UUID]) -> list[uuid.UUID]:
    return order
