"""Performance profiling (brief §10) — slowest endpoints / SQL / stages.

Derives the top-N slow endpoints and pipeline stages from the registry's latency
histograms, and keeps a bounded ring of the slowest SQL statements (captured via a
SQLAlchemy event, no query text with bound parameters — brief §4). Produces an
optimization report on demand; adds no per-request overhead of its own.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any

from app.observability.registry import MetricsRegistry, registry

_STAGE_LATENCY = (
    "campusatlas_hybrid_retrieval_total_ms",
    "campusatlas_reranking_request_total_ms",
    "campusatlas_context_assembly_total_ms",
    "campusatlas_grounded_generation_total_ms",
)


@dataclass(frozen=True, slots=True)
class SlowSample:
    label: str
    duration_ms: float


class PerformanceProfiler:
    def __init__(self, *, max_samples: int = 128) -> None:
        self._sql: deque[SlowSample] = deque(maxlen=max_samples)
        self._lock = threading.Lock()

    def record_sql(self, statement: str, duration_ms: float) -> None:
        snippet = " ".join(statement.split())[:120]
        with self._lock:
            self._sql.append(SlowSample(snippet, duration_ms))

    def slowest_sql(self, limit: int = 10) -> list[dict[str, object]]:
        with self._lock:
            samples = sorted(self._sql, key=lambda s: s.duration_ms, reverse=True)[:limit]
        return [{"statement": s.label, "duration_ms": round(s.duration_ms, 3)} for s in samples]

    def report(self, registry: MetricsRegistry, *, limit: int = 10) -> dict[str, object]:
        endpoints: list[dict[str, Any]] = [
            {
                "path": dict(labels).get("path", "?"),
                "p95_ms": round(hist.percentile(95), 3),
                "count": hist.count,
            }
            for (name, labels), hist in registry.histograms().items()
            if name == "campusatlas_api_request_duration_ms" and labels
        ]
        endpoints.sort(key=lambda e: e["p95_ms"], reverse=True)

        stages: list[dict[str, Any]] = []
        for metric in _STAGE_LATENCY:
            hist = registry.histogram(metric)
            if hist is not None and hist.count:
                stages.append(
                    {"stage": metric, "p95_ms": round(hist.percentile(95), 3), "count": hist.count}
                )
        stages.sort(key=lambda s: s["p95_ms"], reverse=True)

        return {
            "slowest_endpoints": endpoints[:limit],
            "slowest_stages": stages,
            "slowest_sql": self.slowest_sql(limit),
        }


profiler = PerformanceProfiler()


def instrument_sql(engine: Any) -> None:
    """Attach SQLAlchemy timing events to `engine` so slow queries are captured.

    Records duration only (no bound parameters, brief §4). Best-effort — a driver
    without event support is skipped. Idempotent per engine."""
    try:
        from sqlalchemy import event

        sync_engine = getattr(engine, "sync_engine", engine)
        if getattr(sync_engine, "_obs_instrumented", False):
            return
        sync_engine._obs_instrumented = True

        @event.listens_for(sync_engine, "before_cursor_execute")
        def _before(
            conn: Any, cursor: Any, statement: Any, parameters: Any, context: Any, executemany: Any
        ) -> None:
            context._obs_start = time.perf_counter()

        @event.listens_for(sync_engine, "after_cursor_execute")
        def _after(
            conn: Any, cursor: Any, statement: Any, parameters: Any, context: Any, executemany: Any
        ) -> None:
            ms = (time.perf_counter() - getattr(context, "_obs_start", time.perf_counter())) * 1000
            profiler.record_sql(str(statement), ms)
            registry.observe("campusatlas_db_query_ms", ms)

    except Exception:  # noqa: BLE001 - instrumentation must never break startup
        pass
