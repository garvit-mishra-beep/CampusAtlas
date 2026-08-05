"""Production APIs + security headers on the real app (brief §10, §19)."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio


async def test_build_endpoint(api_client) -> None:
    resp = await api_client.get("/build")
    assert resp.status_code == 200
    body = resp.json()
    assert "version" in body and "git_sha" in body and "python" in body


async def test_status_endpoint(api_client) -> None:
    resp = await api_client.get("/status")
    assert resp.status_code == 200
    body = resp.json()
    assert "build" in body and "uptime_seconds" in body and "components" in body


async def test_security_headers_on_every_response(api_client) -> None:
    resp = await api_client.get("/health/live")
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert "content-security-policy" in resp.headers
    assert "strict-transport-security" in resp.headers


async def test_health_probes_operational(api_client) -> None:
    for path in ("/health/live", "/health/startup", "/version", "/build", "/status"):
        assert (await api_client.get(path)).status_code == 200
