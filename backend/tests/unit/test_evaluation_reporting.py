"""Reporting + observability exporters (brief §16, §19, §20)."""

from __future__ import annotations

from datetime import UTC, datetime

from app.evaluation.observability import otel_spans, prometheus_exposition
from app.evaluation.reporting import human_report, machine_report
from app.evaluation.types import EvaluationReport, EvaluationScope, QualityGateResult


def _report() -> EvaluationReport:
    return EvaluationReport(
        run_id="run-123",
        created_at=datetime(2026, 7, 11, tzinfo=UTC),
        dataset_name="synthetic",
        dataset_version="v1",
        dataset_checksum="abc123def456",
        scope=EvaluationScope.FULL,
        build_label="main",
        case_count=25,
        retrieval={"recall_at_5": 0.94, "mrr": 0.9},
        reranking={"mrr_improvement": 0.05},
        context={"citation_preservation": 1.0},
        generation={"hallucination_rate": 0.0, "citation_accuracy": 1.0},
        governance_accuracy=1.0,
        hallucination_rate=0.0,
        citation_accuracy=1.0,
        explainability_coverage=1.0,
        latency={"p50_ms": 60.0, "p95_ms": 95.0},
    )


def test_machine_report_is_hashed_and_complete() -> None:
    gate = QualityGateResult(passed=True, checks={"governance_accuracy": True}, failures=[])
    body = machine_report(_report(), gate=gate)
    assert "report" in body and "quality_gate" in body
    assert len(str(body["content_hash"])) == 64


def test_human_report_has_summary_and_tables() -> None:
    text = human_report(_report())
    assert "Executive Summary" in text
    assert "Retrieval" in text
    assert "Governance accuracy" in text


def test_prometheus_exposition_format() -> None:
    text = prometheus_exposition(_report())
    assert "campusatlas_eval_" in text
    assert 'run_id="run-123"' in text
    assert "campusatlas_eval_case_count" in text


def test_otel_spans_have_root_and_stage_children() -> None:
    spans = otel_spans(_report())
    assert spans[0]["name"] == "evaluation.run"
    names = {s["name"] for s in spans}
    assert "evaluation.retrieval" in names
    assert "evaluation.generation" in names
    for span in spans[1:]:
        assert span["parent_span_id"] == "run-123-root"
