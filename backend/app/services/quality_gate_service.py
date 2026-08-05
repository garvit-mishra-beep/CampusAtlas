"""QualityGateService — the definitive release gate (brief §24)."""

from __future__ import annotations

from app.core.config import Settings
from app.evaluation.gates import QualityGateEngine
from app.evaluation.types import EvaluationReport, QualityGateResult, RegressionReport


class QualityGateService:
    def __init__(self, *, settings: Settings) -> None:
        self._engine = QualityGateEngine(
            min_governance_accuracy=settings.evaluation.min_governance_accuracy,
            max_hallucination_rate=settings.evaluation.max_hallucination_rate,
            min_citation_accuracy=settings.evaluation.min_citation_accuracy,
        )

    def evaluate(
        self, report: EvaluationReport, regression: RegressionReport | None = None
    ) -> QualityGateResult:
        return self._engine.evaluate(report, regression)
