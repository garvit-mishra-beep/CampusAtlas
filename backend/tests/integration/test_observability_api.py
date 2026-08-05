"""Observability + health API (brief §5, §11, §16, rule #1)."""

from __future__ import annotations

import pytest

from tests.conftest import auth_headers

pytestmark = pytest.mark.asyncio


# --- health / metrics probes ------------------------------------------------


async def test_liveness_and_startup_are_ok(api_client) -> None:
    assert (await api_client.get("/health/live")).status_code == 200
    assert (await api_client.get("/health/startup")).status_code == 200


async def test_metrics_scrape_endpoint(api_client) -> None:
    await api_client.get("/health/live")  # generate some traffic
    resp = await api_client.get("/metrics")
    assert resp.status_code == 200
    assert "campusatlas_api_requests_total" in resp.text


async def test_every_response_carries_correlation_headers(api_client) -> None:
    resp = await api_client.get("/health/live")
    assert resp.headers.get("x-request-id")
    assert resp.headers.get("x-trace-id")


async def test_inbound_trace_id_is_honoured(api_client) -> None:
    resp = await api_client.get("/health/live", headers={"X-Trace-ID": "trace-abc"})
    assert resp.headers.get("x-trace-id") == "trace-abc"


# --- observability API (admin-only) -----------------------------------------


async def test_metrics_api_formats(api_client, admin_user) -> None:
    await api_client.get("/health/live")
    for fmt in ("json", "prometheus", "csv", "otel"):
        resp = await api_client.get(
            f"/api/v1/observability/metrics?fmt={fmt}", headers=auth_headers(admin_user)
        )
        assert resp.status_code == 200


async def test_traces_alerts_performance(api_client, admin_user) -> None:
    await api_client.get("/health/live")
    for path in ("traces", "alerts", "performance"):
        resp = await api_client.get(
            f"/api/v1/observability/{path}", headers=auth_headers(admin_user)
        )
        assert resp.status_code == 200


async def test_observability_is_admin_only(api_client, viewer_user) -> None:
    resp = await api_client.get("/api/v1/observability/metrics", headers=auth_headers(viewer_user))
    assert resp.status_code == 403


async def test_observability_requires_an_actor(api_client) -> None:
    resp = await api_client.get("/api/v1/observability/alerts")
    assert resp.status_code == 401
