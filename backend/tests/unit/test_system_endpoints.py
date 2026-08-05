"""Tests for the operational endpoints (health / ready / version)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_ok(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_health_sets_request_id_header(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.headers.get("X-Request-ID")


def test_version_reports_metadata(client: TestClient) -> None:
    resp = client.get("/version")
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "CampusAtlas"
    assert body["version"]
    assert body["environment"] == "development"


def test_ready_returns_503_when_dependencies_down(client: TestClient) -> None:
    # No real Postgres/Redis/MinIO in unit tests → readiness must fail closed.
    resp = client.get("/ready")
    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "not_ready"
    assert body["components"] == {
        "database": False,
        "redis": False,
        "storage": False,
        "queue": False,
    }


def test_unknown_route_uses_canonical_error_shape(client: TestClient) -> None:
    resp = client.get("/does-not-exist")
    assert resp.status_code == 404
    body = resp.json()
    # docs/02_TRD.md §6 error contract.
    assert set(body["error"].keys()) == {"code", "message"}
    assert body["error"]["code"] == "not_found"
