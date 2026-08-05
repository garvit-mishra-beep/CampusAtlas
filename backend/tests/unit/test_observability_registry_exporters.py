"""Metrics registry + exporters (brief §3, §12)."""

from __future__ import annotations

from app.observability.exporters import prometheus_text, to_csv, to_json, to_otel
from app.observability.registry import MetricsRegistry


def _registry() -> MetricsRegistry:
    reg = MetricsRegistry(histogram_window=100)
    reg.inc("campusatlas_api_requests_total", 3)
    reg.set_gauge("campusatlas_api_active_requests", 2)
    for ms in (10.0, 20.0, 30.0, 40.0):
        reg.observe("campusatlas_api_request_duration_ms", ms)
    reg.inc("campusatlas_api_requests_total", method="GET", status="200")
    return reg


def test_counter_gauge_histogram() -> None:
    reg = _registry()
    assert reg.counter_value("campusatlas_api_requests_total") == 3
    assert reg.gauge_value("campusatlas_api_active_requests") == 2
    hist = reg.histogram("campusatlas_api_request_duration_ms")
    assert hist is not None
    assert hist.count == 4
    assert hist.max == 40.0
    assert hist.percentile(50) in (20.0, 30.0)


def test_prometheus_exposition() -> None:
    text = prometheus_text(_registry())
    assert "# TYPE campusatlas_api_requests_total counter" in text
    assert "campusatlas_api_request_duration_ms_count" in text
    assert 'method="GET"' in text and 'status="200"' in text


def test_json_and_csv_and_otel() -> None:
    reg = _registry()
    js = to_json(reg)
    assert "counters" in js and "histograms" in js
    assert to_csv(reg).startswith("type,name,labels,value")
    otel = to_otel(reg)
    assert any(m["type"] == "histogram" for m in otel)
    assert any(m["type"] == "sum" for m in otel)


def test_reset_clears_everything() -> None:
    reg = _registry()
    reg.reset()
    assert reg.counters() == {}
    assert reg.histograms() == {}
