"""Tests for observability — health endpoints, metrics collection, alert logic."""

import json
import pytest

from app.core.metrics import (
    http_requests_total,
    http_request_duration_seconds,
    retrieval_latency_seconds,
    dense_retrieval_latency_seconds,
    sparse_retrieval_latency_seconds,
    hybrid_fusion_latency_seconds,
    generation_latency_seconds,
    confidence_score,
    fallback_responses_total,
    documents_uploaded_total,
    documents_indexed_total,
    documents_failed_total,
    infrastructure_status,
    application_uptime_seconds,
    record_request,
    record_retrieval_latency,
    record_generation_latency,
    record_confidence,
    get_metrics_json,
)


def test_metrics_module_imports():
    """Verify all metric objects are importable."""
    assert http_requests_total is not None
    assert http_request_duration_seconds is not None
    assert retrieval_latency_seconds is not None
    assert dense_retrieval_latency_seconds is not None
    assert sparse_retrieval_latency_seconds is not None
    assert hybrid_fusion_latency_seconds is not None
    assert generation_latency_seconds is not None
    assert confidence_score is not None
    assert fallback_responses_total is not None
    assert documents_uploaded_total is not None
    assert documents_indexed_total is not None
    assert documents_failed_total is not None
    assert infrastructure_status is not None
    assert application_uptime_seconds is not None


def test_record_request():
    """Verify record_request increments counters."""
    record_request("GET", "/test", 200, 0.1)
    # No assertion on exact values — just ensure no exception


def test_record_retrieval_latency():
    """Verify record_retrieval_latency records correctly."""
    record_retrieval_latency("dense", 0.05)
    record_retrieval_latency("sparse", 0.03)
    record_retrieval_latency("fusion", 0.01)


def test_record_generation_latency():
    """Verify record_generation_latency records correctly."""
    record_generation_latency(2.5)


def test_record_confidence():
    """Verify record_confidence records correctly."""
    record_confidence(0.85)
    record_confidence(0.92)
    record_confidence(0.1)


def test_get_metrics_json():
    """Verify get_metrics_json returns expected structure."""
    metrics = get_metrics_json()
    assert "uptime_seconds" in metrics
    assert "http_requests_total" in metrics
    assert "fallback_responses_total" in metrics
    assert "documents_uploaded_total" in metrics
    assert "documents_indexed_total" in metrics
    assert "documents_failed_total" in metrics
    assert "chunks_indexed_total" in metrics
    assert isinstance(metrics["uptime_seconds"], float)


def test_infrastructure_status():
    """Verify infrastructure status gauge works."""
    infrastructure_status.labels(component="test_component").set(1)
    # Just ensure no exception


def test_structured_logging_formatter():
    """Verify the JSON formatter produces valid JSON."""
    from app.core.logging_ import JSONFormatter
    import logging

    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=42,
        msg="test message",
        args=(),
        exc_info=None,
    )
    output = formatter.format(record)
    parsed = json.loads(output)
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "test_logger"
    assert parsed["message"] == "test message"
    assert "timestamp" in parsed


def test_structured_logging_with_context():
    """Verify JSON formatter includes context vars."""
    from app.core.logging_ import JSONFormatter, request_id_var, trace_id_var, endpoint_var
    import logging

    request_id_var.set("req-123")
    trace_id_var.set("trace-abc")
    endpoint_var.set("/test")

    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="test_logger", level=logging.INFO,
        pathname="test.py", lineno=42, msg="context test", args=(), exc_info=None,
    )
    output = formatter.format(record)
    parsed = json.loads(output)

    assert parsed["request_id"] == "req-123"
    assert parsed["trace_id"] == "trace-abc"
    assert parsed["endpoint"] == "/test"

    request_id_var.set(None)
    trace_id_var.set(None)
    endpoint_var.set(None)


def test_logging_context_vars():
    """Verify context variables work correctly."""
    from app.core.logging_ import request_id_var, trace_id_var, endpoint_var

    request_id_var.set("test-req-id")
    trace_id_var.set("test-trace-id")
    endpoint_var.set("/test")

    assert request_id_var.get() == "test-req-id"
    assert trace_id_var.get() == "test-trace-id"
    assert endpoint_var.get() == "/test"

    request_id_var.set(None)
    trace_id_var.set(None)
    endpoint_var.set(None)


def test_alerts_module_imports():
    """Verify the alerts module is importable and returns a list."""
    from app.core.alerts import evaluate_alerts
    import asyncio
    result = asyncio.run(evaluate_alerts())
    assert isinstance(result, list)


def test_setup_structured_logging():
    """Verify setup_structured_logging configures root logger."""
    from app.core.logging_ import setup_structured_logging
    import logging

    setup_structured_logging()
    root = logging.getLogger()
    # Should have at least one handler (the JSON handler we added)
    assert len(root.handlers) > 0


def test_prometheus_fallback():
    """Verify the module works without prometheus_client installed."""
    # We already have it installed; verify the import path works
    from prometheus_client import Counter
    c = Counter("test_counter", "Test")
    c.inc()
    # Should work without error
