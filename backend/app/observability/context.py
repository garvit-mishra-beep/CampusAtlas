"""Correlation context — trace id + anonymised actor/tenant (brief §4, rule #1).

Re-exports the logging contextvars and adds the helpers the middleware uses to
populate them. User ids are **hashed** before they touch a log or a trace — the
raw id, documents, and prompts never leave the request boundary (brief §4).
"""

from __future__ import annotations

import hashlib
import uuid

from app.core.logging import (
    request_id_ctx,
    tenant_ctx,
    trace_id_ctx,
    user_hash_ctx,
)

__all__ = [
    "hash_actor",
    "new_trace_id",
    "request_id_ctx",
    "tenant_ctx",
    "trace_id_ctx",
    "user_hash_ctx",
]


def new_trace_id() -> str:
    return uuid.uuid4().hex


def hash_actor(actor_id: str) -> str:
    """A short, stable, non-reversible actor fingerprint for correlation."""
    if not actor_id:
        return "-"
    return hashlib.sha256(actor_id.encode("utf-8")).hexdigest()[:16]
