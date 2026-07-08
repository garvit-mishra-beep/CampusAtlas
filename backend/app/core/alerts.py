"""Alert rules and evaluation engine.

Defines threshold-based alert rules that are evaluated periodically.
Alerts are returned via the /admin/system/alerts endpoint and displayed
in the admin dashboard.
"""

import time
from typing import Any

from app.core.config import settings
from app.core.metrics import (
    get_counter_value,
    http_requests_total,
    fallback_responses_total,
    unknown_question_counter,
    http_request_duration_seconds,
    confidence_score,
    infrastructure_status,
    get_requests_per_minute,
)


def _extract_counter(counter) -> int:
    try:
        if hasattr(counter, '_value'):
            vals = counter._value.values()
            return int(sum(vals) if vals else 0)
        return 0
    except Exception:
        return 0


def _get_latency_p99(histogram) -> float:
    try:
        if hasattr(histogram, '_buckets'):
            buckets = histogram._buckets
            total = float(histogram._sum.get())
            if total == 0:
                return 0.0
            return total / float(histogram._count.get()) * 1.5  # rough p99 estimate
        return 0.0
    except Exception:
        return 0.0


async def evaluate_alerts() -> list[dict[str, Any]]:
    """Evaluate all alert rules against live metrics.

    Returns a list of active alerts with severity, title, message, and value.
    """
    alerts: list[dict[str, Any]] = []
    total_requests = _extract_counter(http_requests_total)

    # 1. Qdrant offline
    qdrant_up = True
    try:
        q_val = infrastructure_status.labels(component="qdrant")._value.get()
        qdrant_up = q_val > 0
    except Exception:
        pass
    if not qdrant_up:
        alerts.append({
            "severity": "critical",
            "title": "Qdrant Offline",
            "message": "Qdrant vector database is not reachable. Retrieval will fail.",
            "value": "down",
            "timestamp": time.time(),
        })

    # 2. Redis offline
    redis_up = True
    try:
        r_val = infrastructure_status.labels(component="redis")._value.get()
        redis_up = r_val > 0
    except Exception:
        pass
    if not redis_up:
        alerts.append({
            "severity": "critical",
            "title": "Redis Offline",
            "message": "Redis cache is not reachable.",
            "value": "down",
            "timestamp": time.time(),
        })

    # 3. Database offline
    pg_up = True
    try:
        p_val = infrastructure_status.labels(component="postgres")._value.get()
        pg_up = p_val > 0
    except Exception:
        pass
    if not pg_up:
        alerts.append({
            "severity": "critical",
            "title": "Database Offline",
            "message": "PostgreSQL database is not reachable.",
            "value": "down",
            "timestamp": time.time(),
        })

    # 4. Fallback rate > threshold (if we have enough requests)
    fallbacks = _extract_counter(fallback_responses_total)
    if total_requests > 10 and fallbacks > 0:
        fallback_rate = fallbacks / total_requests
        if fallback_rate > 0.15:
            alerts.append({
                "severity": "warning",
                "title": "High Fallback Rate",
                "message": f"{fallback_rate:.1%} of responses are fallbacks (target < 15%).",
                "value": f"{fallback_rate:.1%}",
                "timestamp": time.time(),
            })

    # 5. Unknown question rate > threshold
    unknowns = _extract_counter(unknown_question_counter)
    if total_requests > 10 and unknowns > 0:
        unknown_rate = unknowns / total_requests
        if unknown_rate > 0.20:
            alerts.append({
                "severity": "warning",
                "title": "High Unknown Question Rate",
                "message": f"{unknown_rate:.1%} of queries classified as unknown (target < 20%).",
                "value": f"{unknown_rate:.1%}",
                "timestamp": time.time(),
            })

    # 6. Average latency > threshold
    avg_latency = _get_latency_p99(http_request_duration_seconds)
    if avg_latency > 10.0 and total_requests > 5:
        alerts.append({
            "severity": "warning",
            "title": "High Average Latency",
            "message": f"Average latency is {avg_latency:.1f}s (target < 10s).",
            "value": f"{avg_latency:.1f}s",
            "timestamp": time.time(),
        })

    # 7. Error rate > 5%
    if total_requests > 10:
        error_count = 0
        try:
            if hasattr(http_requests_total, '_metrics'):
                for labels, metric in http_requests_total._metrics.items():
                    if labels.get("status", "").startswith("5"):
                        error_count += int(metric._value.get() or 0)
        except Exception:
            pass
        error_rate = error_count / total_requests
        if error_rate > 0.05:
            alerts.append({
                "severity": "critical",
                "title": "High Error Rate",
                "message": f"Error rate is {error_rate:.1%} (target < 5%).",
                "value": f"{error_rate:.1%}",
                "timestamp": time.time(),
            })

    # 8. Temporal worker offline
    try:
        t_val = infrastructure_status.labels(component="temporal")._value.get()
        if t_val == 0:
            alerts.append({
                "severity": "warning",
                "title": "Worker Offline",
                "message": "Background ingestion worker (Temporal) is not reachable.",
                "value": "down",
                "timestamp": time.time(),
            })
    except Exception:
        pass

    return alerts
