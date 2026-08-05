"""Security-hardening middleware (Phase 11 brief §10) — headers + body-size guard.

Adds the standard hardening headers to every response (CSP, HSTS, frame/content-
type/referrer/permissions policies) and rejects over-sized request bodies early
via `Content-Length` (413), before any handler runs. Secure by default; every
value is configurable. This never relaxes an existing protection (rule #2).
"""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from app.core.config import SecuritySettings


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, *, settings: SecuritySettings) -> None:
        super().__init__(app)
        self._s = settings

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > self._s.max_request_body_bytes:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "error": {
                                "code": "request_too_large",
                                "message": "Request body exceeds the configured limit.",
                            }
                        },
                    )
            except ValueError:
                pass

        response = await call_next(request)
        headers = response.headers
        headers.setdefault("X-Content-Type-Options", "nosniff")
        headers.setdefault("X-Frame-Options", self._s.frame_options)
        headers.setdefault("Referrer-Policy", self._s.referrer_policy)
        headers.setdefault("Permissions-Policy", self._s.permissions_policy)
        headers.setdefault("Content-Security-Policy", self._s.content_security_policy)
        headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if self._s.hsts_enabled:
            headers.setdefault(
                "Strict-Transport-Security",
                f"max-age={self._s.hsts_max_age}; includeSubDomains",
            )
        return response
