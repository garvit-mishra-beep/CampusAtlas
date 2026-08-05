"""Metric harvesting + tracing (brief §2, §3, rule #2, #10)."""

from __future__ import annotations

import logging

from app.core.logging import trace_id_ctx
from app.observability.ingest import ObservabilityLogHandler
from app.observability.registry import MetricsRegistry
from app.observability.tracing import Span, TraceCollector


def _record(**fields) -> logging.LogRecord:  # noqa: ANN003
    record = logging.LogRecord("app.metrics", logging.INFO, "", 0, "stage.metric", (), None)
    for key, value in fields.items():
        setattr(record, key, value)
    return record


def test_handler_harvests_metrics_into_registry() -> None:
    reg = MetricsRegistry()
    handler = ObservabilityLogHandler(reg, TraceCollector())
    handler.emit(_record(metric="grounded_generation", total_ms=120.0, prompt_tokens=42, refused=0))
    assert reg.counter_value("campusatlas_grounded_generation_events_total") == 1
    assert reg.histogram("campusatlas_grounded_generation_total_ms").count == 1
    assert reg.counter_value("campusatlas_grounded_generation_prompt_tokens_sum") == 42


def test_handler_synthesises_a_span_within_a_trace() -> None:
    reg = MetricsRegistry()
    collector = TraceCollector()
    collector.start_trace("t1", Span(trace_id="t1", span_id="t1-root", name="http.request"))
    token = trace_id_ctx.set("t1")
    try:
        ObservabilityLogHandler(reg, collector).emit(
            _record(metric="hybrid_retrieval", total_ms=30.0)
        )
    finally:
        trace_id_ctx.reset(token)
    collector.end_trace("t1", status="ok", duration_ms=45.0)
    traces = collector.recent(1)
    assert len(traces) == 1
    names = [s["name"] for s in traces[0]]
    assert "http.request" in names and "hybrid_retrieval" in names


def test_handler_never_raises_on_bad_record() -> None:
    handler = ObservabilityLogHandler(MetricsRegistry(), TraceCollector())
    handler.emit(logging.LogRecord("app.metrics", logging.INFO, "", 0, None, (), None))  # no metric


def test_trace_collector_is_bounded() -> None:
    collector = TraceCollector(max_traces=2)
    for i in range(5):
        tid = f"t{i}"
        collector.start_trace(tid, Span(trace_id=tid, span_id=f"{tid}-root", name="http.request"))
        collector.end_trace(tid, status="ok", duration_ms=1.0)
    assert len(collector.recent(10)) == 2  # ring buffer capped
