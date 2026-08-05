"""Distributed tracing (brief §2) — in-process, OpenTelemetry-shaped.

A request opens a root span (middleware); each pipeline stage that logs a metric
becomes a child span (synthesised by `ingest`), so every request is traceable
end-to-end without touching the pipeline (rule #3, #10). Completed traces live in
a bounded ring buffer for the `/traces` API. No tracing SDK dependency — spans
export as OpenTelemetry-shaped dicts (rule #6, #8).
"""

from __future__ import annotations

import threading
import uuid
from collections import deque
from dataclasses import dataclass, field


@dataclass(slots=True)
class Span:
    trace_id: str
    span_id: str
    name: str
    parent_span_id: str | None = None
    duration_ms: float = 0.0
    status: str = "ok"
    error: str | None = None
    attributes: dict[str, object] = field(default_factory=dict)

    def as_otel(self) -> dict[str, object]:
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "name": self.name,
            "duration_ms": round(self.duration_ms, 3),
            "status": self.status,
            "error": self.error,
            "attributes": self.attributes,
        }


def new_span_id() -> str:
    return uuid.uuid4().hex[:16]


class TraceCollector:
    def __init__(self, *, max_traces: int = 256) -> None:
        self._active: dict[str, list[Span]] = {}
        self._completed: deque[list[Span]] = deque(maxlen=max_traces)
        self._lock = threading.Lock()

    def start_trace(self, trace_id: str, root: Span) -> None:
        with self._lock:
            self._active[trace_id] = [root]

    def add_span(self, trace_id: str, span: Span) -> None:
        with self._lock:
            spans = self._active.get(trace_id)
            if spans is not None:
                spans.append(span)

    def end_trace(self, trace_id: str, *, status: str, duration_ms: float) -> None:
        with self._lock:
            spans = self._active.pop(trace_id, None)
            if not spans:
                return
            root = spans[0]
            root.status = status
            root.duration_ms = duration_ms
            self._completed.append(spans)

    def recent(self, limit: int = 50) -> list[list[dict[str, object]]]:
        with self._lock:
            traces = list(self._completed)[-limit:]
        return [[s.as_otel() for s in trace] for trace in reversed(traces)]

    def reset(self) -> None:
        with self._lock:
            self._active.clear()
            self._completed.clear()


collector = TraceCollector()
