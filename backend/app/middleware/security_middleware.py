"""Security middleware — body size limits and security headers."""

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings


MAX_BODY_SIZE = 2 * 1024 * 1024  # 2 MB default for non-upload requests


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject requests whose Content-Length exceeds a threshold.

    Protects against large-body DoS attacks on non-upload endpoints.
    Upload endpoints have their own per-file size enforcement.
    """

    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                size = int(content_length)
            except ValueError:
                size = 0
            if size > MAX_BODY_SIZE:
                # Allow upload paths which have their own size check
                if not request.url.path.startswith("/documents/upload"):
                    return Response(
                        status_code=413,
                        content="Request body too large",
                    )
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add hardening headers to every response."""

    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "0"  # Deprecated but still seen by some proxies
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response
