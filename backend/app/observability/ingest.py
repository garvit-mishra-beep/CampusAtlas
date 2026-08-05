"""Metric harvesting (brief §3, rule #2, #10) — the non-invasive bridge.

Every pipeline stage already emits a structured record on the `app.metrics`
logger (`record_*_metrics`). This logging handler reads those records and updates
the metrics registry and the current trace — so every stage emits metrics and a
span, with **zero changes to the pipeline**. It is defensive by construction:
observability must never break the app, so a bad record is swallowed.

Field mapping: `*_ms` → histogram; token/count fields → cumulative counter;
booleans/other numerics → gauge. A record carrying a total duration becomes a
child span under the active request's trace.
"""

from __future__ import annotations

import contextlib
import logging
import re

from app.core.logging import trace_id_ctx
from app.observability.registry import MetricsRegistry
from app.observability.tracing import Span, TraceCollector, new_span_id

_SANITIZE = re.compile(r"[^a-zA-Z0-9_]")

# Standard LogRecord attributes + our correlation fields — not metrics.
_RESERVED = frozenset(
    [
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "taskName",
        "request_id",
        "trace_id",
        "user_hash",
        "tenant",
        "metric",
        "message",
        "asctime",
    ]
)


def _sanitize(text: str) -> str:
    return _SANITIZE.sub("_", text.strip().lower())


class ObservabilityLogHandler(logging.Handler):
    def __init__(self, registry: MetricsRegistry, collector: TraceCollector) -> None:
        super().__init__()
        self._registry = registry
        self._collector = collector

    def emit(self, record: logging.LogRecord) -> None:
        # Observability must never break the app.
        with contextlib.suppress(Exception):
            self._ingest(record)

    def _ingest(self, record: logging.LogRecord) -> None:
        metric = str(getattr(record, "metric", None) or record.getMessage())
        base = f"campusatlas_{_sanitize(metric)}"
        self._registry.inc(f"{base}_events_total")

        total_ms: float | None = None
        for key, value in record.__dict__.items():
            if key in _RESERVED or not isinstance(value, int | float):
                continue
            fv = float(value)
            metric_name = f"{base}_{_sanitize(key)}"
            if key.endswith("_ms"):
                self._registry.observe(metric_name, fv)
                if key in ("total_ms", "total_duration_ms"):
                    total_ms = fv
            elif "token" in key or key.endswith("_count") or key == "count":
                self._registry.inc(f"{metric_name}_sum", fv)
            else:
                self._registry.set_gauge(metric_name, fv)

        trace_id = trace_id_ctx.get()
        if trace_id != "-" and total_ms is not None:
            self._collector.add_span(
                trace_id,
                Span(
                    trace_id=trace_id,
                    span_id=new_span_id(),
                    name=metric,
                    parent_span_id=f"{trace_id}-root",
                    duration_ms=total_ms,
                ),
            )


def install(
    registry: MetricsRegistry, collector: TraceCollector, *, logger_name: str = "app.metrics"
) -> ObservabilityLogHandler:
    """Attach the harvesting handler to the metrics logger. Idempotent."""
    logger = logging.getLogger(logger_name)
    for existing in list(logger.handlers):
        if isinstance(existing, ObservabilityLogHandler):
            logger.removeHandler(existing)
    handler = ObservabilityLogHandler(registry, collector)
    logger.addHandler(handler)
    return handler
