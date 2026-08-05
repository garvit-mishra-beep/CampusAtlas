"""Chunking metrics (brief §18).

Same seam as `app.ingestion.metrics`: structured records on the `app.metrics`
logger, ready for a collector in the observability phase. Never logs chunk
contents (brief §19).
"""

from __future__ import annotations

from collections import Counter

from app.chunking.types import PlannedChunk
from app.chunking.validator import ValidationIssue
from app.core.logging import get_logger

_metrics_logger = get_logger("app.metrics")


def record_chunking_metrics(
    *,
    document_version_id: str,
    chunks: list[PlannedChunk],
    issues: list[ValidationIssue],
    duration_ms: int,
) -> None:
    sizes = [chunk.char_count for chunk in chunks]
    type_counts = Counter(chunk.chunk_type.value for chunk in chunks)
    issue_counts = Counter(issue.code.value for issue in issues)

    _metrics_logger.info(
        "ingestion.chunking",
        extra={
            "metric": "ingestion_chunking",
            "document_version_id": document_version_id,
            "chunks_per_document": len(chunks),
            "avg_chunk_chars": round(sum(sizes) / len(sizes), 1) if sizes else 0,
            "largest_chunk_chars": max(sizes) if sizes else 0,
            "smallest_chunk_chars": min(sizes) if sizes else 0,
            "chunk_types": dict(type_counts),
            "validation_failures": sum(issue_counts.values()),
            "validation_failure_codes": dict(issue_counts),
            "duration_ms": duration_ms,
        },
    )
