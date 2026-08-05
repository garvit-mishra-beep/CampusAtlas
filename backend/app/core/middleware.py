"""HTTP middleware: request-id, distributed-trace, and access logging (Phase 10).

Cross-cutting request plumbing — not business logic. Each request gets a
correlation id (`X-Request-ID`) and a trace id (`X-Trace-ID`), both echoed on the
response and bound to the logging/trace contextvars, so every log line, metric,
and span for the request is correlated (rule #1). API-level metrics and the root
trace span are recorded here in-memory (O(1), non-blocking, brief §15). All of
this is defensive: an observability failure never breaks the request.
"""

from __future__ import annotations

import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import get_logger, request_id_ctx, trace_id_ctx, user_hash_ctx
from app.observability.context import hash_actor, new_trace_id
from app.observability.registry import registry
from app.observability.tracing import Span, collector

REQUEST_ID_HEADER = "X-Request-ID"
TRACE_ID_HEADER = "X-Trace-ID"

_logger = get_logger("app.access")


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        trace_id = request.headers.get(TRACE_ID_HEADER) or new_trace_id()
        actor_hash = hash_actor(request.headers.get("X-Actor-Id", ""))

        req_token = request_id_ctx.set(request_id)
        trace_token = trace_id_ctx.set(trace_id)
        user_token = user_hash_ctx.set(actor_hash)
        request.state.request_id = request_id
        request.state.trace_id = trace_id

        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        collector.start_trace(
            trace_id,
            Span(
                trace_id=trace_id,
                span_id=f"{trace_id}-root",
                name="http.request",
                attributes={"method": request.method, "path": path},
            ),
        )
        registry.inc("campusatlas_api_active_requests", 1.0)
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            elapsed_ms = (time.perf_counter() - start) * 1000
            self._record(request.method, path, 500, elapsed_ms, trace_id, errored=True)
            _logger.exception(
                "request failed",
                extra={"method": request.method, "path": path, "duration_ms": round(elapsed_ms, 2)},
            )
            raise
        finally:
            registry.inc("campusatlas_api_active_requests", -1.0)
            request_id_ctx.reset(req_token)
            trace_id_ctx.reset(trace_token)
            user_hash_ctx.reset(user_token)

        elapsed_ms = (time.perf_counter() - start) * 1000
        self._record(
            request.method, path, status_code, elapsed_ms, trace_id, errored=status_code >= 500
        )
        response.headers[REQUEST_ID_HEADER] = request_id
        response.headers[TRACE_ID_HEADER] = trace_id
        _logger.info(
            "request completed",
            extra={
                "method": request.method,
                "path": path,
                "status_code": status_code,
                "duration_ms": round(elapsed_ms, 2),
            },
        )
        return response

    @staticmethod
    def _record(
        method: str, path: str, status: int, elapsed_ms: float, trace_id: str, *, errored: bool
    ) -> None:
        registry.inc("campusatlas_api_requests_total")
        registry.inc("campusatlas_api_requests_total", method=method, status=str(status))
        if errored:
            registry.inc("campusatlas_api_errors_total")
        registry.observe("campusatlas_api_request_duration_ms", elapsed_ms)
        registry.observe("campusatlas_api_request_duration_ms", elapsed_ms, path=path)
        collector.end_trace(trace_id, status="error" if errored else "ok", duration_ms=elapsed_ms)
