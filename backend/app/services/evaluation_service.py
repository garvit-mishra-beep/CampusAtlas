"""EvaluationService — the evaluation orchestrator (brief §1, §17).

    dataset → run pipeline (runner) → aggregate → regression vs baseline
            → quality gate → machine/human report → persist (immutable)

Produces the definitive quality gate for a build (rule #10) and stores an
immutable, versioned, tamper-evident record (rules #2, #8).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.logging import get_logger
from app.embedding.provider import EmbeddingProvider
from app.evaluation.aggregator import aggregate
from app.evaluation.golden import GoldenDataset
from app.evaluation.runner import EvaluationRunner
from app.evaluation.types import (
    EvaluationReport,
    EvaluationScope,
    QualityGateResult,
    RegressionReport,
)
from app.generation.provider import LLMProvider
from app.models.evaluation_run import EvaluationRun
from app.repositories.evaluation import EvaluationRepository
from app.reranking.provider import CrossEncoderProvider
from app.services.quality_gate_service import QualityGateService
from app.services.regression_service import RegressionService
from app.services.reporting_service import ReportingService

_logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class EvaluationOutcome:
    report: EvaluationReport
    regression: RegressionReport | None
    gate: QualityGateResult
    run: EvaluationRun


class EvaluationService:
    def __init__(
        self,
        session: AsyncSession,
        session_factory: async_sessionmaker,
        *,
        settings: Settings,
        embedding_provider: EmbeddingProvider,
        reranker_provider: CrossEncoderProvider,
        llm_provider: LLMProvider | None = None,
    ) -> None:
        self._settings = settings
        self._repo = EvaluationRepository(session)
        self._runner = EvaluationRunner(
            session_factory,
            settings=settings,
            embedding_provider=embedding_provider,
            reranker_provider=reranker_provider,
            llm_provider=llm_provider,
        )
        self._regression = RegressionService(self._repo, settings=settings)
        self._gate = QualityGateService(settings=settings)
        self._reporting = ReportingService()

    async def run(
        self,
        dataset: GoldenDataset,
        *,
        institution_id: uuid.UUID,
        scope: EvaluationScope,
        build_label: str,
        compare_baseline: bool = True,
        concurrency: int | None = None,
    ) -> EvaluationOutcome:
        run_id = uuid.uuid4()
        results = await self._runner.run(
            dataset.cases, institution_id=institution_id, scope=scope, concurrency=concurrency
        )
        report = aggregate(
            results, dataset=dataset, scope=scope, run_id=str(run_id), build_label=build_label
        )
        regression = (
            await self._regression.compare_to_baseline(report, build_label=build_label)
            if compare_baseline
            else None
        )
        gate = self._gate.evaluate(report, regression)
        machine = self._reporting.machine(report, regression=regression, gate=gate)

        run_row = EvaluationRun(
            id=run_id,
            dataset_name=dataset.name,
            dataset_version=dataset.version,
            dataset_checksum=dataset.checksum,
            scope=scope.value,
            build_label=build_label,
            case_count=report.case_count,
            governance_accuracy=report.governance_accuracy,
            hallucination_rate=report.hallucination_rate,
            citation_accuracy=report.citation_accuracy,
            explainability_coverage=report.explainability_coverage,
            passed=gate.passed,
            report=machine,
            report_hash=str(machine["content_hash"]),
        )
        await self._repo.save(run_row)
        _logger.info(
            "evaluation run stored",
            extra={"run_id": str(run_id), "passed": gate.passed, "scope": scope.value},
        )
        return EvaluationOutcome(report=report, regression=regression, gate=gate, run=run_row)
