"""Ingestion metrics (brief §22).

No metrics backend (Prometheus/OTel) is wired yet — that's an observability
phase. This module emits each metric as a structured log record on a dedicated
`app.metrics` logger with a `metric` field, so the numbers are captured now and
a later collector can scrape/forward them without changing call sites. Keeping
it a thin, replaceable seam matches TRD §2 (simplicity over infrastructure).

Tracked (brief §22): parsing duration, normalization duration, pages parsed,
OCR usage, parsing success/failure. Never includes document content.
"""

from __future__ import annotations

from app.core.logging import get_logger

_metrics_logger = get_logger("app.metrics")


def record_parse_metrics(
    *,
    document_version_id: str,
    parser_name: str,
    success: bool,
    duration_ms: int,
    pages: int,
    ocr_used: bool,
    tables: int,
    headings: int,
    reason_code: str | None = None,
) -> None:
    """Emit one structured metric record for a completed (or failed) ingestion."""

    _metrics_logger.info(
        "ingestion.parse",
        extra={
            "metric": "ingestion_parse",
            "document_version_id": document_version_id,
            "parser": parser_name,
            "success": success,
            "duration_ms": duration_ms,
            "pages_parsed": pages,
            "ocr_used": ocr_used,
            "tables_found": tables,
            "headings_found": headings,
            "reason_code": reason_code,
        },
    )


def record_normalize_metrics(*, document_version_id: str, duration_ms: int) -> None:
    _metrics_logger.info(
        "ingestion.normalize",
        extra={
            "metric": "ingestion_normalize",
            "document_version_id": document_version_id,
            "duration_ms": duration_ms,
        },
    )
