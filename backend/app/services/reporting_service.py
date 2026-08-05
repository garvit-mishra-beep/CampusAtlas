"""ReportingService — machine + human reports and observability exports (brief §16, §19, §20)."""

from __future__ import annotations

from app.evaluation.observability import otel_spans, prometheus_exposition
from app.evaluation.reporting import human_report, machine_report
from app.evaluation.types import EvaluationReport, QualityGateResult, RegressionReport


class ReportingService:
    def machine(
        self,
        report: EvaluationReport,
        *,
        regression: RegressionReport | None = None,
        gate: QualityGateResult | None = None,
    ) -> dict[str, object]:
        return machine_report(report, regression=regression, gate=gate)

    def human(
        self,
        report: EvaluationReport,
        *,
        regression: RegressionReport | None = None,
        gate: QualityGateResult | None = None,
    ) -> str:
        return human_report(report, regression=regression, gate=gate)

    def prometheus(self, report: EvaluationReport) -> str:
        return prometheus_exposition(report)

    def otel(self, report: EvaluationReport) -> list[dict[str, object]]:
        return otel_spans(report)
