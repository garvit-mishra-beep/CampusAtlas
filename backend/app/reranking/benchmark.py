"""Reranking benchmark harness (brief §19, §20).

Compares two ranking paths over the same cases — Hybrid Retrieval alone versus
Hybrid Retrieval + Cross-Encoder — and reports the quality deltas alongside
latency percentiles. It reuses `evaluate_reranking` for quality so the benchmark
and the evaluation gate can never disagree.

Memory/CPU (brief §19) are process-level properties captured by ops tooling at
run time (they need `psutil`, deliberately not a project dependency); this pure
harness owns the parts that must be reproducible in CI: quality and latency.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

from app.reranking.evaluation import (
    RerankEvaluationCase,
    RerankEvaluationReport,
    evaluate_reranking,
)


@dataclass(frozen=True, slots=True)
class LatencyStats:
    samples: int
    p50_ms: float
    p95_ms: float
    p99_ms: float
    mean_ms: float
    max_ms: float


def latency_stats(samples_ms: Sequence[float]) -> LatencyStats:
    if not samples_ms:
        return LatencyStats(0, 0.0, 0.0, 0.0, 0.0, 0.0)
    ordered = sorted(samples_ms)

    def pct(p: float) -> float:
        idx = min(len(ordered) - 1, int(round((p / 100) * (len(ordered) - 1))))
        return ordered[idx]

    return LatencyStats(
        samples=len(ordered),
        p50_ms=round(pct(50), 2),
        p95_ms=round(pct(95), 2),
        p99_ms=round(pct(99), 2),
        mean_ms=round(sum(ordered) / len(ordered), 2),
        max_ms=round(ordered[-1], 2),
    )


@dataclass(frozen=True, slots=True)
class RerankBenchmarkReport:
    quality: RerankEvaluationReport
    baseline_latency: LatencyStats
    combined_latency: LatencyStats
    mrr_improvement_pct: float
    ndcg_improvement_pct: float

    def as_dict(self) -> dict[str, object]:
        return {
            "quality": self.quality.as_dict(),
            "baseline_latency_ms": self.baseline_latency.__dict__,
            "combined_latency_ms": self.combined_latency.__dict__,
            "mrr_improvement_pct": round(self.mrr_improvement_pct, 2),
            "ndcg_improvement_pct": round(self.ndcg_improvement_pct, 2),
        }


async def benchmark_reranking(
    cases: Sequence[RerankEvaluationCase],
    baseline_ranker: Callable[[str], Awaitable[list[uuid.UUID]]],
    reranked_ranker: Callable[[str], Awaitable[list[uuid.UUID]]],
    *,
    k: int = 5,
) -> RerankBenchmarkReport:
    """Run both paths, timing each call, and produce a comparison report."""
    baseline_samples: list[float] = []
    combined_samples: list[float] = []

    async def timed(
        fn: Callable[[str], Awaitable[list[uuid.UUID]]], query: str, sink: list[float]
    ) -> list[uuid.UUID]:
        start = time.perf_counter()
        order = await fn(query)
        sink.append((time.perf_counter() - start) * 1000)
        return order

    quality = await evaluate_reranking(
        cases,
        lambda q: timed(baseline_ranker, q, baseline_samples),
        lambda q: timed(reranked_ranker, q, combined_samples),
        k=k,
    )

    def pct(delta: float, base: float) -> float:
        return (delta / base * 100) if base else 0.0

    return RerankBenchmarkReport(
        quality=quality,
        baseline_latency=latency_stats(baseline_samples),
        combined_latency=latency_stats(combined_samples),
        mrr_improvement_pct=pct(quality.mrr_improvement, quality.baseline_mrr),
        ndcg_improvement_pct=pct(quality.ndcg_improvement, quality.baseline_ndcg),
    )
