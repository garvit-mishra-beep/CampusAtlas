"""Reranking metrics (brief §14).

Same seam as the retrieval/embedding metrics: structured records on the
`app.metrics` logger. Never logs passages, queries, or evidence (brief §15) —
only counts, latencies, and aggregate scores.

Percentile latencies (brief §14) are an aggregate property of a run, not of a
single request; they are computed by the benchmark harness (`benchmark.py`) over
many requests. Per-request records carry the raw latencies that feed them.
"""

from __future__ import annotations

from app.core.logging import get_logger

_metrics_logger = get_logger("app.metrics")


def record_reranking_metrics(
    *,
    model: str,
    reranked: bool,
    fallback_reason: str | None,
    candidate_count: int,
    final_count: int,
    duplicates_removed: int,
    dropped_below_confidence: int,
    promotions: int,
    demotions: int,
    average_score: float,
    inference_ms: int,
    total_ms: int,
    over_budget: bool,
) -> None:
    throughput = (candidate_count / inference_ms * 1000) if inference_ms else 0.0
    _metrics_logger.info(
        "reranking.request",
        extra={
            "metric": "reranking_request",
            "model": model,
            "reranked": reranked,
            "fallback_reason": fallback_reason,
            "candidate_count": candidate_count,
            "final_candidate_count": final_count,
            "duplicates_removed": duplicates_removed,
            "duplicate_removal_rate": (
                round(duplicates_removed / candidate_count, 4) if candidate_count else 0.0
            ),
            "dropped_below_confidence": dropped_below_confidence,
            "promotions": promotions,
            "demotions": demotions,
            "promotion_rate": round(promotions / final_count, 4) if final_count else 0.0,
            "demotion_rate": round(demotions / final_count, 4) if final_count else 0.0,
            "average_score": round(average_score, 4),
            "cross_encoder_latency_ms": inference_ms,
            "inference_throughput_pps": round(throughput, 2),
            "total_ms": total_ms,
            "over_budget": over_budget,
        },
    )


def record_model_load(*, model: str, duration_ms: int, device: str) -> None:
    _metrics_logger.info(
        "reranking.model_loaded",
        extra={
            "metric": "reranking_model_load",
            "model": model,
            "model_load_ms": duration_ms,
            "device": device,
        },
    )
