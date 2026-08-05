"""Benchmark reporting (brief §16, §20) — machine-readable + human-readable.

Every report is versioned (it carries the dataset version + run id) and
tamper-evident (a content hash over the machine-readable body, brief §23, rule
#8). No manual spreadsheets: both forms are generated from the same
`EvaluationReport`.
"""

from __future__ import annotations

import hashlib
import json

from app.evaluation.types import EvaluationReport, QualityGateResult, RegressionReport


def machine_report(
    report: EvaluationReport,
    *,
    regression: RegressionReport | None = None,
    gate: QualityGateResult | None = None,
) -> dict[str, object]:
    body: dict[str, object] = {"report": report.as_dict()}
    if regression is not None:
        body["regression"] = regression.as_dict()
    if gate is not None:
        body["quality_gate"] = gate.as_dict()
    body["content_hash"] = _hash(body)
    return body


def _hash(body: dict[str, object]) -> str:
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _table(title: str, metrics: dict[str, float]) -> str:
    if not metrics:
        return ""
    lines = [f"### {title}", "", "| Metric | Value |", "| --- | --- |"]
    lines += [f"| {k} | {round(v, 4)} |" for k, v in metrics.items()]
    return "\n".join(lines) + "\n"


def human_report(
    report: EvaluationReport,
    *,
    regression: RegressionReport | None = None,
    gate: QualityGateResult | None = None,
) -> str:
    passed = gate.passed if gate else "n/a"
    out = [
        f"# CampusAtlas Evaluation Report — {report.build_label}",
        "",
        "## Executive Summary",
        "",
        f"- Run: `{report.run_id}` | Scope: **{report.scope.value}** | Cases: {report.case_count}",
        f"- Dataset: {report.dataset_name} v{report.dataset_version} "
        f"(`{report.dataset_checksum[:12]}…`)",
        f"- Governance accuracy: **{round(report.governance_accuracy * 100, 2)}%**",
        f"- Hallucination rate: **{round(report.hallucination_rate * 100, 2)}%**",
        f"- Citation accuracy: **{round(report.citation_accuracy * 100, 2)}%**",
        f"- Explainability coverage: **{round(report.explainability_coverage * 100, 2)}%**",
        f"- Quality gate: **{'PASS' if passed is True else 'FAIL' if passed is False else passed}**",
        "",
        _table("Retrieval", report.retrieval),
        _table("Reranking", report.reranking),
        _table("Context Assembly", report.context),
        _table("Grounded Generation", report.generation),
        _table("Latency (ms)", report.latency),
    ]
    if regression is not None:
        out.append("## Regression vs Baseline\n")
        out.append(f"- Baseline: `{regression.baseline_run_id}`")
        out.append(f"- Regressed: **{regression.regressed}**")
        if regression.regressions:
            out.append("\n**Regressions:**")
            out += [
                f"- `{d.metric}`: {round(d.baseline, 4)} → {round(d.current, 4)} "
                f"({round(d.delta, 4):+})"
                for d in regression.regressions
            ]
        out.append("")
    if report.failures:
        out.append("## Failures\n")
        out += [f"- `{f['case_id']}`: {f['reason']}" for f in report.failures[:50]]
        out.append("")
    if gate is not None and gate.failures:
        out.append("## Quality Gate Failures\n")
        out += [f"- {name}" for name in gate.failures]
    return "\n".join(part for part in out if part is not None)
