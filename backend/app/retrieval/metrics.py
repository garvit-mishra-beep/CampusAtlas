"""Retrieval metrics (brief §13). Structured records on the `app.metrics` logger.

Never logs query text or chunk content — only counts, latencies, and rates.
"""

from __future__ import annotations

from app.core.logging import get_logger

_metrics_logger = get_logger("app.metrics")


def record_retrieval_metrics(
    *,
    dense_latency_ms: int,
    sparse_latency_ms: int,
    fusion_ms: int,
    validation_ms: int,
    total_ms: int,
    candidate_count: int,
    dense_hits: int,
    sparse_hits: int,
    dropped: int,
    degraded: bool,
    cache_hit: bool,
    over_budget: bool,
) -> None:
    fused_inputs = dense_hits + sparse_hits
    duplicate_rate = (
        round(1 - candidate_count / fused_inputs, 4) if fused_inputs and not cache_hit else 0.0
    )
    _metrics_logger.info(
        "retrieval.request",
        extra={
            "metric": "retrieval_request",
            "dense_latency_ms": dense_latency_ms,
            "sparse_latency_ms": sparse_latency_ms,
            "fusion_ms": fusion_ms,
            "validation_ms": validation_ms,
            "total_latency_ms": total_ms,
            "candidate_count": candidate_count,
            "dense_hits": dense_hits,
            "sparse_hits": sparse_hits,
            "dropped_count": dropped,
            "duplicate_rate": duplicate_rate,
            "degraded": degraded,
            "cache_hit": cache_hit,
            "over_budget": over_budget,
        },
    )
