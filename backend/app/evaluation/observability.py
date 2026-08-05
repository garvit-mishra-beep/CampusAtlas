"""Observability exporters (brief §19) — pure, no server, no new deps.

Renders an `EvaluationReport` into formats external systems consume:

* `prometheus_exposition` — Prometheus text exposition format (scrapeable).
* `otel_spans` — OpenTelemetry-style span dicts (one root span + a child per
  pipeline stage) so a run is traceable.

The actual Prometheus/Grafana/OTel *deployment* is infrastructure (out of scope
per the Phase 9 constraints, ADR-011 D2); these renderers make integration a
configuration step, not a code change.
"""

from __future__ import annotations

import re

from app.evaluation.types import EvaluationReport

_SANITIZE = re.compile(r"[^a-zA-Z0-9_]")


def _metric_name(stage: str, key: str) -> str:
    return _SANITIZE.sub("_", f"campusatlas_eval_{stage}_{key}")


def prometheus_exposition(report: EvaluationReport) -> str:
    labels = f'{{run_id="{report.run_id}",scope="{report.scope.value}"}}'
    lines: list[str] = []
    for metric, value in sorted(report.metrics_flat().items()):
        stage, _, key = metric.partition(".")
        name = _metric_name(stage if key else "core", key or stage)
        lines.append(f"# TYPE {name} gauge")
        lines.append(f"{name}{labels} {value}")
    lines.append(f"campusatlas_eval_case_count{labels} {report.case_count}")
    return "\n".join(lines) + "\n"


def otel_spans(report: EvaluationReport) -> list[dict[str, object]]:
    root: dict[str, object] = {
        "name": "evaluation.run",
        "trace_id": report.run_id,
        "span_id": f"{report.run_id}-root",
        "attributes": {
            "dataset.version": report.dataset_version,
            "dataset.checksum": report.dataset_checksum,
            "scope": report.scope.value,
            "case_count": report.case_count,
            "governance_accuracy": report.governance_accuracy,
            "hallucination_rate": report.hallucination_rate,
            "citation_accuracy": report.citation_accuracy,
        },
    }
    spans: list[dict[str, object]] = [root]
    for stage, metrics in (
        ("retrieval", report.retrieval),
        ("reranking", report.reranking),
        ("context", report.context),
        ("generation", report.generation),
    ):
        if metrics:
            spans.append(
                {
                    "name": f"evaluation.{stage}",
                    "trace_id": report.run_id,
                    "span_id": f"{report.run_id}-{stage}",
                    "parent_span_id": f"{report.run_id}-root",
                    "attributes": dict(metrics),
                }
            )
    return spans
