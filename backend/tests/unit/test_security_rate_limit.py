"""Security headers, body-size guard, and rate limiting (brief §10, §12)."""

from __future__ import annotations

from app.core.config import get_settings
from app.core.rate_limit import RateLimiter, RateLimitMiddleware
from app.core.security_middleware import SecurityHeadersMiddleware
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient


def _security(**overrides):  # noqa: ANN003
    return get_settings().security.model_copy(update=overrides)


def _app(settings):  # noqa: ANN001
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware, settings=settings)
    app.add_middleware(RateLimitMiddleware, settings=settings)

    @app.get("/x")
    async def _x() -> dict[str, bool]:
        return {"ok": True}

    @app.post("/upload")
    async def _upload() -> dict[str, bool]:
        return {"ok": True}

    return app


def _client(app):  # noqa: ANN001
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


# --- rate limiter -----------------------------------------------------------


def test_rate_limiter_allows_then_blocks() -> None:
    limiter = RateLimiter()
    assert limiter.check("k", limit=2, window_seconds=60)[0] is True
    assert limiter.check("k", limit=2, window_seconds=60)[0] is True
    allowed, retry_after = limiter.check("k", limit=2, window_seconds=60)
    assert allowed is False
    assert retry_after >= 1


async def test_rate_limit_middleware_returns_429() -> None:
    settings = _security(
        rate_limit_enabled=True, rate_limit_default=2, rate_limit_window_seconds=60
    )
    async with _client(_app(settings)) as client:
        assert (await client.get("/x")).status_code == 200
        assert (await client.get("/x")).status_code == 200
        third = await client.get("/x")
    assert third.status_code == 429
    assert third.headers["retry-after"]


async def test_rate_limit_disabled_passes_through() -> None:
    settings = _security(rate_limit_enabled=False, rate_limit_default=1)
    async with _client(_app(settings)) as client:
        for _ in range(5):
            assert (await client.get("/x")).status_code == 200


# --- security headers + body size -------------------------------------------


async def test_security_headers_present() -> None:
    async with _client(_app(_security(rate_limit_enabled=False))) as client:
        resp = await client.get("/x")
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in resp.headers["content-security-policy"]
    assert "max-age=" in resp.headers["strict-transport-security"]


async def test_oversized_body_is_rejected() -> None:
    settings = _security(rate_limit_enabled=False, max_request_body_bytes=5)
    async with _client(_app(settings)) as client:
        resp = await client.post("/upload", content=b"much-larger-than-five-bytes")
    assert resp.status_code == 413
    assert resp.json()["error"]["code"] == "request_too_large"
