"""Quality gates — the definitive release gate (brief §24, rule #10).

Applies the non-negotiable checks: governance accuracy (rule #5), hallucination
rate (rule #6), citation accuracy (rule #7), and no silent regression (rule #4).
A single failing check fails the gate.
"""

from __future__ import annotations

from app.evaluation.types import EvaluationReport, QualityGateResult, RegressionReport


class QualityGateEngine:
    def __init__(
        self,
        *,
        min_governance_accuracy: float = 1.0,
        max_hallucination_rate: float = 0.0,
        min_citation_accuracy: float = 1.0,
    ) -> None:
        self._min_gov = min_governance_accuracy
        self._max_hallucination = max_hallucination_rate
        self._min_citation = min_citation_accuracy

    def evaluate(
        self, report: EvaluationReport, regression: RegressionReport | None = None
    ) -> QualityGateResult:
        checks = {
            "governance_accuracy": report.governance_accuracy >= self._min_gov,
            "hallucination_rate": report.hallucination_rate <= self._max_hallucination,
            "citation_accuracy": report.citation_accuracy >= self._min_citation,
            "no_regression": regression is None or not regression.regressed,
        }
        failures = [name for name, ok in checks.items() if not ok]
        return QualityGateResult(passed=not failures, checks=checks, failures=failures)
