"""Structured, production-grade JSON logging.

Requirements (Phase 1 brief §4, docs/03_ARCHITECTURE.md §7): every log line
carries a request id, timestamp, level, module, and message. Request ids flow
via a contextvar so any log emitted while handling a request is automatically
correlated, without threading an id through every function signature.

Output is JSON in production (LOG_JSON=true) — one object per line, suitable for
ingestion by a log aggregator. A plain console format is available for local
development readability.
"""

from __future__ import annotations

import logging
import sys
from contextvars import ContextVar

try:
    # python-json-logger >=3.1 moved the formatter here.
    from pythonjsonlogger.json import JsonFormatter
except ImportError:  # pragma: no cover - older python-json-logger fallback
    from pythonjsonlogger.jsonlogger import JsonFormatter

# Correlates every log record emitted during a single request. Set by the
# request-context middleware; "-" when logging outside a request (startup, etc.).
request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")
# Distributed-trace id (Phase 10). Every request gets one; it flows to every log
# line and every metric/span emitted during the request (rule #1).
trace_id_ctx: ContextVar[str] = ContextVar("trace_id", default="-")
# Anonymised actor + tenant (never the raw user id / documents — brief §4).
user_hash_ctx: ContextVar[str] = ContextVar("user_hash", default="-")
tenant_ctx: ContextVar[str] = ContextVar("tenant", default="-")


class RequestIdFilter(logging.Filter):
    """Inject the request/trace correlation ids and anonymised actor context onto
    every record so formatters (and log aggregators) can use them."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get()
        record.trace_id = trace_id_ctx.get()
        record.user_hash = user_hash_ctx.get()
        record.tenant = tenant_ctx.get()
        return True


def _build_formatter(json_output: bool) -> logging.Formatter:
    if json_output:
        # `rename_fields` + explicit format string guarantees the required
        # fields are present and consistently named in the JSON output.
        return JsonFormatter(
            "%(asctime)s %(levelname)s %(name)s %(request_id)s %(trace_id)s "
            "%(user_hash)s %(tenant)s %(message)s",
            rename_fields={
                "asctime": "timestamp",
                "levelname": "level",
                "name": "module",
            },
            timestamp=True,
        )
    return logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | req=%(request_id)s "
        "trace=%(trace_id)s | %(message)s"
    )


def configure_logging(*, level: str = "INFO", json_output: bool = True) -> None:
    """Configure root logging. Idempotent — safe to call from app lifespan.

    Replaces any pre-existing handlers so uvicorn's default formatting doesn't
    coexist with ours, and routes uvicorn/sqlalchemy loggers through the same
    handler for a single, uniform log stream.
    """

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_build_formatter(json_output))
    handler.addFilter(RequestIdFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())

    # Align noisy third-party loggers with our handler/level. uvicorn.access is
    # silenced because our own middleware emits a structured access log.
    for name in ("uvicorn", "uvicorn.error", "sqlalchemy.engine"):
        lg = logging.getLogger(name)
        lg.handlers.clear()
        lg.propagate = True
    logging.getLogger("uvicorn.access").disabled = True


def get_logger(name: str) -> logging.Logger:
    """Return a module-scoped logger. Prefer `get_logger(__name__)` at import."""

    return logging.getLogger(name)
