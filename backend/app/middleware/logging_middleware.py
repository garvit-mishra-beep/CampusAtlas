"""Request logging middleware.

Generates a unique request_id per request, captures timing, status
code, and user information, and writes a single structured JSON log
line per request.
"""

import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging_ import request_id_var, trace_id_var, endpoint_var
from app.core.metrics import http_requests_in_flight, record_request


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Assigns request_id, tracks timing, logs structured JSON."""

    async def dispatch(self, request: Request, call_next):
        req_id = str(uuid.uuid4())
        trace_id = request.headers.get("X-Trace-Id", req_id)
        request_id_var.set(req_id)
        trace_id_var.set(trace_id)
        endpoint_var.set(request.url.path)

        http_requests_in_flight.inc()
        start = time.time()

        try:
            response: Response = await call_next(request)
            duration = time.time() - start
            record_request(request.method, request.url.path, response.status_code, duration)

            response.headers["X-Request-Id"] = req_id
            return response
        except Exception as exc:
            duration = time.time() - start
            record_request(request.method, request.url.path, 500, duration)
            raise
        finally:
            http_requests_in_flight.dec()
            request_id_var.set(None)
            trace_id_var.set(None)
            endpoint_var.set(None)
