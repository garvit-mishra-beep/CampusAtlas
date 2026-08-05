"""Regression engine + quality gates (brief §15, §24)."""

from __future__ import annotations

from datetime import UTC, datetime

from app.evaluation.gates import QualityGateEngine
from app.evaluation.regression import RegressionEngine
from app.evaluation.types import (
    EvaluationReport,
    EvaluationScope,
    metrics_flat_from_dict,
)


def _report(
    run_id: str = "r1",
    *,
    governance: float = 1.0,
    hallucination: float = 0.0,
    citation: float = 1.0,
    retrieval: dict | None = None,
    latency: dict | None = None,
) -> EvaluationReport:
    return EvaluationReport(
        run_id=run_id,
        created_at=datetime.now(UTC),
        dataset_name="d",
        dataset_version="1",
        dataset_checksum="x",
        scope=EvaluationScope.CONTEXT,
        build_label="b",
        case_count=10,
        retrieval=retrieval if retrieval is not None else {"recall_at_5": 0.90},
        reranking={},
        context={},
        generation={},
        governance_accuracy=governance,
        hallucination_rate=hallucination,
        citation_accuracy=citation,
        explainability_coverage=1.0,
        latency=latency if latency is not None else {"p50_ms": 50.0},
    )


def test_regression_detected_on_metric_drop() -> None:
    base = _report("b", retrieval={"recall_at_5": 0.90})
    cur = _report("c", retrieval={"recall_at_5": 0.80})
    report = RegressionEngine().compare(base, cur)
    assert report.regressed
    assert any(d.metric == "retrieval.recall_at_5" and d.regressed for d in report.deltas)


def test_improvement_is_not_a_regression() -> None:
    base = _report("b", retrieval={"recall_at_5": 0.80})
    cur = _report("c", retrieval={"recall_at_5": 0.95})
    report = RegressionEngine().compare(base, cur)
    assert not report.regressed
    assert report.improvements


def test_hallucination_increase_regresses() -> None:
    base = _report("b", hallucination=0.0)
    cur = _report("c", hallucination=0.05)
    assert RegressionEngine().compare(base, cur).regressed


def test_latency_increase_beyond_tolerance_regresses() -> None:
    base = _report("b", latency={"p50_ms": 50.0})
    cur = _report("c", latency={"p50_ms": 100.0})
    assert RegressionEngine().compare(base, cur).regressed


def test_metrics_flat_from_dict_roundtrips() -> None:
    report = _report(retrieval={"recall_at_5": 0.9})
    flat = metrics_flat_from_dict(report.as_dict())
    assert flat["governance_accuracy"] == 1.0
    assert flat["retrieval.recall_at_5"] == 0.9


# --- gates ------------------------------------------------------------------


def test_gate_passes_on_clean_report() -> None:
    result = QualityGateEngine().evaluate(_report())
    assert result.passed
    assert result.failures == []


def test_gate_fails_on_governance_leak() -> None:
    result = QualityGateEngine().evaluate(_report(governance=0.9))
    assert not result.passed
    assert "governance_accuracy" in result.failures


def test_gate_fails_on_hallucination() -> None:
    result = QualityGateEngine().evaluate(_report(hallucination=0.1))
    assert not result.passed
    assert "hallucination_rate" in result.failures


def test_gate_fails_on_regression() -> None:
    base = _report("b", retrieval={"recall_at_5": 0.9})
    cur = _report("c", retrieval={"recall_at_5": 0.5})
    regression = RegressionEngine().compare(base, cur)
    result = QualityGateEngine().evaluate(cur, regression)
    assert not result.passed
    assert "no_regression" in result.failures
