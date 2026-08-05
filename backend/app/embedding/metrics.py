"""Semantic-indexing metrics (brief §12).

Same seam as the ingestion/chunking metrics: structured records on the
`app.metrics` logger. Never logs an embedding itself (brief §13).
"""

from __future__ import annotations

from app.core.logging import get_logger

_metrics_logger = get_logger("app.metrics")


def record_batch_metrics(
    *,
    document_version_id: str,
    model: str,
    batch_index: int,
    batch_size: int,
    duration_ms: int,
    token_total: int,
) -> None:
    throughput = (batch_size / duration_ms * 1000) if duration_ms else 0.0
    _metrics_logger.info(
        "indexing.batch",
        extra={
            "metric": "indexing_batch",
            "document_version_id": document_version_id,
            "model": model,
            "batch_index": batch_index,
            "batch_size": batch_size,
            "duration_ms": duration_ms,
            "chunks_per_second": round(throughput, 2),
            "avg_token_count": round(token_total / batch_size, 1) if batch_size else 0,
        },
    )


def record_indexing_metrics(
    *,
    document_version_id: str,
    model: str,
    model_version: str,
    embedded: int,
    skipped: int,
    reused: int,
    failures: int,
    batch_size: int,
    duration_ms: int,
    token_total: int,
    success: bool,
    reason_code: str | None = None,
) -> None:
    total = embedded + skipped + reused
    _metrics_logger.info(
        "indexing.document",
        extra={
            "metric": "indexing_document",
            "document_version_id": document_version_id,
            "model": model,
            "model_version": model_version,
            "success": success,
            "chunks_total": total,
            "chunks_embedded": embedded,
            "chunks_skipped": skipped,
            "chunks_reused": reused,
            "incremental_updates": embedded,
            "embedding_failures": failures,
            "batch_size": batch_size,
            "duration_ms": duration_ms,
            "embedding_throughput_cps": (
                round(embedded / duration_ms * 1000, 2) if duration_ms and embedded else 0.0
            ),
            "avg_token_count": round(token_total / embedded, 1) if embedded else 0,
            "reason_code": reason_code,
        },
    )
