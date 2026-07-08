"""Structured JSON logging for CampusAtlas.

Replaces ad-hoc %-format logging with structured JSON records.
Every log line includes timestamp, level, logger name, message,
and (when available) request_id, trace_id, user_id, and endpoint.

Usage:
    from app.core.logging_ import get_logger
    logger = get_logger(__name__)
    logger.info("Hello", extra={"key": "value"})
"""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Optional

# Context variables populated by the logging middleware
request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
trace_id_var: ContextVar[Optional[str]] = ContextVar("trace_id", default=None)
user_id_var: ContextVar[Optional[str]] = ContextVar("user_id", default=None)
endpoint_var: ContextVar[Optional[str]] = ContextVar("endpoint", default=None)


class JSONFormatter(logging.Formatter):
    """Formats log records as newline-delimited JSON."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, object] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Add context vars if set
        req_id = request_id_var.get()
        if req_id:
            log_entry["request_id"] = req_id
        tr_id = trace_id_var.get()
        if tr_id:
            log_entry["trace_id"] = tr_id
        uid = user_id_var.get()
        if uid:
            log_entry["user_id"] = uid
        ep = endpoint_var.get()
        if ep:
            log_entry["endpoint"] = ep

        # Add exception info if present
        if record.exc_info and record.exc_info[0]:
            log_entry["exception"] = self.formatException(record.exc_info)

        # Add any extra fields from the caller
        if hasattr(record, "extra_fields"):
            log_entry.update(record.extra_fields)

        return json.dumps(log_entry, default=str)


def setup_structured_logging(level: int = logging.INFO) -> None:
    """Configure the root logger with the JSON formatter."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    root = logging.getLogger()
    root.setLevel(level)
    # Remove existing handlers and add ours
    root.handlers.clear()
    root.addHandler(handler)

    # Suppress noisy third-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("sentence_transformers").setLevel(logging.WARNING)


class StructuredLogger(logging.Logger):
    """Logger subclass that passes extra fields to JSON formatter."""

    def _log(
        self,
        level: int,
        msg: object,
        args: tuple[object, ...],
        exc_info: object = None,
        extra: object = None,
        **kwargs: object,
    ) -> None:
        if extra is None:
            extra_obj: dict[str, object] = {}
        else:
            extra_obj = dict(extra) if isinstance(extra, dict) else {}
        if extra_obj:
            extra_obj = {"extra_fields": extra_obj}
        super()._log(level, msg, args, exc_info=exc_info, extra=extra_obj)


logging.setLoggerClass(StructuredLogger)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
