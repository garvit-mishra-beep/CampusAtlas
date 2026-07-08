"""Admin system endpoints — metrics, health, alerts for the dashboard.

All endpoints are gated by require_role("admin") at the router level
(applied via admin/router.py).
"""

import logging
import time
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser, require_role
from app.core.metrics import (
    get_metrics_json,
    get_requests_per_minute,
    http_requests_total,
    fallback_responses_total,
    unknown_question_counter,
    documents_uploaded_total,
    documents_indexed_total,
    documents_failed_total,
    _start_time,
)
from app.db.session import get_async_db

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/system/health")
async def admin_system_health(
    _admin: CurrentUser = Depends(require_role("admin")),
):
    """Detailed system health for the admin dashboard."""
    from app.api.health import (
        _check_postgres,
        _check_redis,
        _check_qdrant,
        _check_embedding_model,
        _check_generation_model,
        _check_worker,
    )

    checks = {
        "postgres": await _check_postgres(),
        "redis": _check_redis(),
        "qdrant": _check_qdrant(),
        "embedding_model": _check_embedding_model(),
        "generation_model": _check_generation_model(),
        "worker": await _check_worker(),
    }
    all_ok = all(v["status"] == "ok" for v in checks.values())
    return {
        "status": "healthy" if all_ok else "degraded",
        "uptime_seconds": time.time() - _start_time,
        "version": "1.0.0",
        "checks": checks,
    }


@router.get("/system/metrics")
async def admin_system_metrics(
    _admin: CurrentUser = Depends(require_role("admin")),
):
    """Live metrics snapshot for the admin dashboard."""
    return {
        "application": {
            "version": "1.0.0",
            "uptime_seconds": round(time.time() - _start_time, 2),
            "python_version": __import__("sys").version,
        },
        "traffic": {
            "total_requests": _get_counter(http_requests_total),
            "requests_per_minute": round(get_requests_per_minute(), 2),
            "fallback_responses": _get_counter(fallback_responses_total),
            "unknown_questions": _get_counter(unknown_question_counter),
        },
        "ingestion": {
            "documents_uploaded": _get_counter(documents_uploaded_total),
            "documents_indexed": _get_counter(documents_indexed_total),
            "documents_failed": _get_counter(documents_failed_total),
        },
    }


@router.get("/system/alerts")
async def admin_system_alerts(
    _admin: CurrentUser = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_async_db),
):
    """Current alert status — checks all rules against live metrics."""
    from app.core.alerts import evaluate_alerts
    alerts = await evaluate_alerts()
    return {
        "critical": [a for a in alerts if a["severity"] == "critical"],
        "warning": [a for a in alerts if a["severity"] == "warning"],
        "info": [a for a in alerts if a["severity"] == "info"],
        "total_alerts": len(alerts),
        "evaluated_at": time.time(),
    }


def _get_counter(counter) -> int:
    try:
        if hasattr(counter, '_value'):
            vals = counter._value.values()
            return int(sum(vals) if vals else 0)
        return 0
    except Exception:
        return 0
