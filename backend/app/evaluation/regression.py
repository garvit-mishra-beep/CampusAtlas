"""Continuous regression engine (brief §15).

Compares a current report against a baseline, metric by metric, direction-aware
(lower-is-better for hallucination/latency, higher-is-better otherwise). A metric
that worsens beyond tolerance is a regression; the run regresses if ANY metric
does. Deterministic and reproducible (rules #1, #3, #4).
"""

from __future__ import annotations

from app.evaluation.types import (
    LOWER_IS_BETTER,
    EvaluationReport,
    MetricDelta,
    RegressionReport,
)


class RegressionEngine:
    def __init__(self, *, tolerance: float = 0.01, latency_tolerance: float = 0.10) -> None:
        self._tol = tolerance
        self._latency_tol = latency_tolerance

    def compare(self, baseline: EvaluationReport, current: EvaluationReport) -> RegressionReport:
        return self.compare_flat(
            baseline.run_id, current.run_id, baseline.metrics_flat(), current.metrics_flat()
        )

    def compare_flat(
        self,
        baseline_id: str,
        current_id: str,
        base: dict[str, float],
        cur: dict[str, float],
    ) -> RegressionReport:
        deltas: list[MetricDelta] = []
        for metric in sorted(set(base) & set(cur)):
            b, c = base[metric], cur[metric]
            delta = c - b
            regressed, improved = self._classify(metric, b, delta)
            deltas.append(MetricDelta(metric, b, c, delta, regressed, improved))
        return RegressionReport(
            baseline_run_id=baseline_id,
            current_run_id=current_id,
            deltas=deltas,
            regressed=any(d.regressed for d in deltas),
        )

    def _classify(self, metric: str, baseline: float, delta: float) -> tuple[bool, bool]:
        if metric.startswith("latency."):
            allowed = self._latency_tol * max(abs(baseline), 1.0)
            return delta > allowed, delta < -allowed
        if metric in LOWER_IS_BETTER:  # lower is better
            return delta > self._tol, delta < -self._tol
        # higher is better
        return delta < -self._tol, delta > self._tol
