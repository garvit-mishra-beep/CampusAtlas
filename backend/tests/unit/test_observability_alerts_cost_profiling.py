"""Alerts + cost + profiling (brief §6, §7, §10)."""

from __future__ import annotations

from app.core.config import get_settings
from app.observability.alerts import AlertEngine, Severity
from app.observability.cost import CostTracker
from app.observability.profiling import PerformanceProfiler
from app.observability.registry import MetricsRegistry


def _obs():
    return get_settings().observability


# --- alerts -----------------------------------------------------------------


def test_no_alerts_on_clean_registry() -> None:
    assert AlertEngine(_obs()).evaluate(MetricsRegistry()) == []


def test_hallucination_and_citation_alerts_fire() -> None:
    reg = MetricsRegistry()
    reg.set_gauge("campusatlas_grounded_generation_unsupported_sentences", 1)
    reg.set_gauge("campusatlas_grounded_generation_fabricated_citations", 2)
    names = {a.name for a in AlertEngine(_obs()).evaluate(reg)}
    assert "hallucination_detected" in names
    assert "citation_failure" in names


def test_high_error_rate_is_critical() -> None:
    reg = MetricsRegistry()
    reg.inc("campusatlas_api_requests_total", 100)
    reg.inc("campusatlas_api_errors_total", 40)
    alerts = AlertEngine(_obs()).evaluate(reg)
    err = next(a for a in alerts if a.name == "high_error_rate")
    assert err.severity is Severity.CRITICAL


def test_readiness_failures_raise_alerts() -> None:
    alerts = AlertEngine(_obs()).evaluate(
        MetricsRegistry(),
        readiness={"database": False, "redis": True, "storage": True, "queue": True},
    )
    assert any(a.name == "database_unavailable" for a in alerts)


# --- cost -------------------------------------------------------------------


def test_cost_summary_counts_tokens() -> None:
    reg = MetricsRegistry()
    reg.inc("campusatlas_grounded_generation_prompt_tokens_sum", 1000)
    reg.inc("campusatlas_grounded_generation_completion_tokens_sum", 500)
    summary = CostTracker(_obs()).summary(reg)
    assert summary.prompt_tokens == 1000
    assert summary.total_tokens == 1500
    assert summary.total_cost_usd == 0.0  # default prices are 0


# --- profiling --------------------------------------------------------------


def test_profiler_reports_slowest() -> None:
    reg = MetricsRegistry()
    for ms in (5.0, 500.0):
        reg.observe("campusatlas_api_request_duration_ms", ms, path="/api/v1/chat")
    profiler = PerformanceProfiler()
    profiler.record_sql("SELECT * FROM chunks WHERE id = $1", 12.0)
    report = profiler.report(reg)
    assert report["slowest_endpoints"]
    assert report["slowest_endpoints"][0]["path"] == "/api/v1/chat"
    assert report["slowest_sql"][0]["statement"].startswith("SELECT")
