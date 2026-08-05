"""RegressionService — compare a report against the persisted baseline (brief §15)."""

from __future__ import annotations

from app.core.config import Settings
from app.evaluation.regression import RegressionEngine
from app.evaluation.types import (
    EvaluationReport,
    RegressionReport,
    metrics_flat_from_dict,
)
from app.models.evaluation_run import EvaluationRun
from app.repositories.evaluation import EvaluationRepository


class RegressionService:
    def __init__(self, repository: EvaluationRepository, *, settings: Settings) -> None:
        self._repo = repository
        self._engine = RegressionEngine(
            tolerance=settings.evaluation.regression_tolerance,
            latency_tolerance=settings.evaluation.latency_regression_tolerance,
        )

    async def compare_to_baseline(
        self, current: EvaluationReport, *, build_label: str | None = None
    ) -> RegressionReport | None:
        baseline = await self._repo.latest_baseline(build_label=build_label)
        if baseline is None:
            return None
        return self.against(baseline, current)

    def against(self, baseline: EvaluationRun, current: EvaluationReport) -> RegressionReport:
        stored = baseline.report.get("report", {}) if isinstance(baseline.report, dict) else {}
        base_flat = metrics_flat_from_dict(stored)
        return self._engine.compare_flat(
            str(baseline.id), current.run_id, base_flat, current.metrics_flat()
        )
