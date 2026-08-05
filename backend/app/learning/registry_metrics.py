"""Learning Artifact Registry — observability.

Structured records on the `app.metrics` logger (same non-invasive pattern as the
generation pipeline), harvested by the existing observability platform. No content
is logged — only counts, scores, states, and latencies.
"""

from __future__ import annotations

from app.core.logging import get_logger

_metrics_logger = get_logger("app.metrics")


def record_registry_metrics(
    *,
    artifact_type: str,
    action: str,  # register | dedup | cache_hit | cache_miss | validate | lifecycle
    version: str = "",
    grounding_score: float = 0.0,
    citation_coverage: float = 0.0,
    lifecycle_state: str = "",
    status: str = "",
    latency_ms: int = 0,
    deduplicated: bool = False,
    cache_hit: bool = False,
    evaluation_passed: bool | None = None,
) -> None:
    _metrics_logger.info(
        f"learning_artifact.{action}",
        extra={
            "metric": "learning_artifact_registry",
            "artifact_type": artifact_type,
            "action": action,
            "version": version,
            "grounding_score": round(grounding_score, 4),
            "citation_coverage": round(citation_coverage, 4),
            "lifecycle_state": lifecycle_state,
            "status": status,
            "latency_ms": latency_ms,
            "deduplicated": deduplicated,
            "cache_hit": cache_hit,
            "evaluation_passed": evaluation_passed,
        },
    )
