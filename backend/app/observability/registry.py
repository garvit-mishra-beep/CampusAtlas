"""In-memory metrics registry (brief §3) — counters, gauges, histograms.

Low-overhead by design (brief §15): every update is O(1) under a short lock, and
histograms keep a bounded sample window for percentiles. Nothing here blocks the
request path. Metric names follow Prometheus conventions; labels are stored on the
key so the exporters can render them.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field

Labels = tuple[tuple[str, str], ...]


def _key(name: str, labels: dict[str, str] | None) -> tuple[str, Labels]:
    items: Labels = tuple(sorted((labels or {}).items()))
    return (name, items)


@dataclass(slots=True)
class Histogram:
    window: int
    count: int = 0
    total: float = 0.0
    max: float = 0.0
    _samples: deque[float] = field(default_factory=deque)

    def observe(self, value: float) -> None:
        self.count += 1
        self.total += value
        self.max = max(self.max, value)
        self._samples.append(value)
        while len(self._samples) > self.window:
            self._samples.popleft()

    @property
    def mean(self) -> float:
        return (self.total / self.count) if self.count else 0.0

    def percentile(self, pct: float) -> float:
        if not self._samples:
            return 0.0
        ordered = sorted(self._samples)
        idx = min(len(ordered) - 1, int(round((pct / 100) * (len(ordered) - 1))))
        return ordered[idx]


class MetricsRegistry:
    def __init__(self, *, histogram_window: int = 1_024) -> None:
        self._window = histogram_window
        self._counters: dict[tuple[str, Labels], float] = {}
        self._gauges: dict[tuple[str, Labels], float] = {}
        self._histograms: dict[tuple[str, Labels], Histogram] = {}
        self._lock = threading.Lock()

    def inc(self, name: str, value: float = 1.0, **labels: str) -> None:
        key = _key(name, labels)
        with self._lock:
            self._counters[key] = self._counters.get(key, 0.0) + value

    def set_gauge(self, name: str, value: float, **labels: str) -> None:
        with self._lock:
            self._gauges[_key(name, labels)] = value

    def observe(self, name: str, value: float, **labels: str) -> None:
        key = _key(name, labels)
        with self._lock:
            hist = self._histograms.get(key)
            if hist is None:
                hist = self._histograms[key] = Histogram(window=self._window)
            hist.observe(value)

    # --- readers ------------------------------------------------------------

    def counters(self) -> dict[tuple[str, Labels], float]:
        with self._lock:
            return dict(self._counters)

    def gauges(self) -> dict[tuple[str, Labels], float]:
        with self._lock:
            return dict(self._gauges)

    def histograms(self) -> dict[tuple[str, Labels], Histogram]:
        with self._lock:
            return dict(self._histograms)

    def counter_value(self, name: str, **labels: str) -> float:
        return self.counters().get(_key(name, labels), 0.0)

    def gauge_value(self, name: str, **labels: str) -> float:
        return self.gauges().get(_key(name, labels), 0.0)

    def histogram(self, name: str, **labels: str) -> Histogram | None:
        return self.histograms().get(_key(name, labels))

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._gauges.clear()
            self._histograms.clear()


# Process-wide registry. One instance the middleware, ingest handler, and
# exporters all share.
registry = MetricsRegistry()
