"""Rate limiting (Phase 11 brief §12) — per-client sliding window.

Protects the API, generation, upload, evaluation, and admin surfaces with
configurable per-window limits. In-memory and per-instance (a Redis-backed
distributed limiter is a future enhancement — documented in ADR-013); a limiter
failure fails **open** so it can never take the API down. Rejections return 429
with `Retry-After`.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from app.core.config import SecuritySettings


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, *, limit: int, window_seconds: float) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            cutoff = now - window_seconds
            while hits and hits[0] < cutoff:
                hits.popleft()
            if len(hits) >= limit:
                retry_after = int(window_seconds - (now - hits[0])) + 1
                return False, max(retry_after, 1)
            hits.append(now)
            return True, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, *, settings: SecuritySettings) -> None:
        super().__init__(app)
        self._s = settings
        self._limiter = RateLimiter()

    def _limit_for(self, path: str) -> tuple[str, int]:
        if "/chat" in path:
            return "generation", self._s.rate_limit_generation
        if "upload" in path:
            return "upload", self._s.rate_limit_upload
        if "/evaluation" in path:
            return "evaluation", self._s.rate_limit_evaluation
        if "/observability" in path:
            return "admin", self._s.rate_limit_admin
        return "default", self._s.rate_limit_default

    def _client(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not self._s.rate_limit_enabled:
            return await call_next(request)
        try:
            bucket, limit = self._limit_for(request.url.path)
            key = f"{bucket}:{self._client(request)}"
            allowed, retry_after = self._limiter.check(
                key, limit=limit, window_seconds=self._s.rate_limit_window_seconds
            )
        except Exception:  # noqa: BLE001 - a limiter failure must never break the API
            return await call_next(request)

        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"error": {"code": "rate_limited", "message": "Too many requests."}},
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)
