"""Standards-compliant metric exporters (brief §12, rule #8) — pure.

Renders the registry into Prometheus text exposition, JSON, CSV, and an
OpenTelemetry-shaped metric list. Provider-independent (rule #6): no client
library, no server — just the wire formats external systems consume.
"""

from __future__ import annotations

import io
import re

from app.observability.registry import Labels, MetricsRegistry

_SANITIZE = re.compile(r"[^a-zA-Z0-9_:]")
_PCTS = (50, 95, 99)


def _name(raw: str) -> str:
    return _SANITIZE.sub("_", raw)


def _labels(labels: Labels) -> str:
    if not labels:
        return ""
    inner = ",".join(f'{_name(k)}="{v}"' for k, v in labels)
    return "{" + inner + "}"


def prometheus_text(registry: MetricsRegistry) -> str:
    lines: list[str] = []
    for (name, labels), value in sorted(registry.counters().items()):
        lines.append(f"# TYPE {_name(name)} counter")
        lines.append(f"{_name(name)}{_labels(labels)} {value}")
    for (name, labels), value in sorted(registry.gauges().items()):
        lines.append(f"# TYPE {_name(name)} gauge")
        lines.append(f"{_name(name)}{_labels(labels)} {value}")
    for (name, labels), hist in sorted(registry.histograms().items()):
        base = _name(name)
        lines.append(f"# TYPE {base} summary")
        lbl = _labels(labels)
        for pct in _PCTS:
            q = _labels((*labels, ("quantile", str(pct / 100))))
            lines.append(f"{base}{q} {hist.percentile(pct)}")
        lines.append(f"{base}_sum{lbl} {hist.total}")
        lines.append(f"{base}_count{lbl} {hist.count}")
    return "\n".join(lines) + "\n"


def to_json(registry: MetricsRegistry) -> dict[str, object]:
    def render(name: str, labels: Labels) -> str:
        return name + (f"{dict(labels)}" if labels else "")

    return {
        "counters": {render(n, lbl): v for (n, lbl), v in registry.counters().items()},
        "gauges": {render(n, lbl): v for (n, lbl), v in registry.gauges().items()},
        "histograms": {
            render(n, lbl): {
                "count": h.count,
                "sum": round(h.total, 3),
                "mean": round(h.mean, 3),
                "max": round(h.max, 3),
                "p50": round(h.percentile(50), 3),
                "p95": round(h.percentile(95), 3),
                "p99": round(h.percentile(99), 3),
            }
            for (n, lbl), h in registry.histograms().items()
        },
    }


def to_csv(registry: MetricsRegistry) -> str:
    buf = io.StringIO()
    buf.write("type,name,labels,value\n")
    for (name, labels), value in registry.counters().items():
        buf.write(f'counter,{name},"{dict(labels)}",{value}\n')
    for (name, labels), value in registry.gauges().items():
        buf.write(f'gauge,{name},"{dict(labels)}",{value}\n')
    for (name, labels), hist in registry.histograms().items():
        buf.write(f'histogram_p95,{name},"{dict(labels)}",{hist.percentile(95)}\n')
    return buf.getvalue()


def to_otel(registry: MetricsRegistry) -> list[dict[str, object]]:
    metrics: list[dict[str, object]] = []
    for (name, labels), value in registry.counters().items():
        metrics.append(
            {"name": _name(name), "type": "sum", "attributes": dict(labels), "value": value}
        )
    for (name, labels), value in registry.gauges().items():
        metrics.append(
            {"name": _name(name), "type": "gauge", "attributes": dict(labels), "value": value}
        )
    for (name, labels), hist in registry.histograms().items():
        metrics.append(
            {
                "name": _name(name),
                "type": "histogram",
                "attributes": dict(labels),
                "count": hist.count,
                "sum": hist.total,
                "p95": hist.percentile(95),
            }
        )
    return metrics
