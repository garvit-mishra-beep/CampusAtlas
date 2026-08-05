"""Context Assembly metrics (brief §18).

Structured records on the `app.metrics` logger — same seam as retrieval/reranking.
Never logs evidence, passages, or queries (brief §19): only counts, ratios, and
latencies.
"""

from __future__ import annotations

from app.core.logging import get_logger

_metrics_logger = get_logger("app.metrics")


def record_context_metrics(
    *,
    sufficient: bool,
    retrieved_count: int,
    expanded_count: int,
    removed_count: int,
    compressed_count: int,
    tables_reconstructed: int,
    lists_reconstructed: int,
    dropped_over_budget: int,
    final_block_count: int,
    token_count: int,
    token_budget: int,
    citation_coverage: float,
    confidence: float,
    total_ms: int,
    over_budget: bool,
) -> None:
    _metrics_logger.info(
        "context.assembled",
        extra={
            "metric": "context_assembly",
            "sufficient": sufficient,
            "retrieved_count": retrieved_count,
            "expanded_count": expanded_count,
            "removed_count": removed_count,
            "compressed_count": compressed_count,
            "tables_reconstructed": tables_reconstructed,
            "lists_reconstructed": lists_reconstructed,
            "dropped_over_budget": dropped_over_budget,
            "final_block_count": final_block_count,
            "expansion_rate": (
                round(expanded_count / retrieved_count, 4) if retrieved_count else 0.0
            ),
            "dedup_rate": round(removed_count / retrieved_count, 4) if retrieved_count else 0.0,
            "token_count": token_count,
            "token_budget": token_budget,
            "budget_utilization": round(token_count / token_budget, 4) if token_budget else 0.0,
            "citation_coverage": round(citation_coverage, 4),
            "context_confidence": round(confidence, 4),
            "total_ms": total_ms,
            "over_budget": over_budget,
        },
    )
