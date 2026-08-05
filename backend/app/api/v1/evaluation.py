"""Evaluation-platform endpoints (`/api/v1/evaluation`) — brief §17.

All endpoints are admin-only (unauthorized-evaluation guard, brief §23). `/run`
and `/regression` execute the pipeline over a golden dataset and persist an
immutable, versioned report; `/history` and `/report/{id}` read them; `/golden`
builds/validates a dataset without running it.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1.dependencies import AdminActor
from app.core.config import Settings
from app.core.dependencies import (
    EmbeddingProviderDep,
    LLMProviderDep,
    RerankerProviderDep,
    SessionDep,
    SessionFactoryDep,
    SettingsDep,
)
from app.core.exceptions import AppError, NotFoundError
from app.embedding.provider import EmbeddingProvider
from app.evaluation.golden import GoldenDataset
from app.evaluation.types import EvaluationScope
from app.generation.provider import LLMProvider
from app.reranking.provider import CrossEncoderProvider
from app.services.evaluation_service import EvaluationOutcome, EvaluationService
from app.services.golden_dataset_service import GoldenDatasetService

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


# --- schemas ----------------------------------------------------------------


class EvaluationRunRequest(BaseModel):
    institution_id: uuid.UUID
    scope: EvaluationScope = EvaluationScope.CONTEXT
    build_label: str = Field(default="local", max_length=255)
    dataset_size: int = Field(default=50, ge=1, le=20_000)
    dataset_seed: int = 0
    golden_dataset_json: str | None = None
    compare_baseline: bool = True
    concurrency: int | None = Field(default=None, ge=1, le=64)


class GoldenRequest(BaseModel):
    size: int = Field(default=200, ge=1, le=20_000)
    seed: int = 0
    name: str = "synthetic"
    version: str = "synthetic-v1"
    golden_dataset_json: str | None = None


class GoldenResponse(BaseModel):
    name: str
    version: str
    checksum: str
    case_count: int


class RunResponse(BaseModel):
    run_id: str
    passed: bool
    report: dict
    regression: dict | None
    quality_gate: dict


class HistoryItem(BaseModel):
    run_id: str
    created_at: str
    build_label: str
    scope: str
    passed: bool
    governance_accuracy: float
    hallucination_rate: float
    citation_accuracy: float


class HistoryResponse(BaseModel):
    runs: list[HistoryItem]


# --- helpers ----------------------------------------------------------------


def _dataset(size: int, seed: int, golden_json: str | None) -> GoldenDataset:
    service = GoldenDatasetService()
    if golden_json:
        return service.load(golden_json)
    return service.generate(size, seed=seed)


def _service(
    session: AsyncSession,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    embedder: EmbeddingProvider,
    reranker: CrossEncoderProvider,
    llm: LLMProvider | None,
) -> EvaluationService:
    return EvaluationService(
        session,
        session_factory,
        settings=settings,
        embedding_provider=embedder,
        reranker_provider=reranker,
        llm_provider=llm,
    )


def _needs_llm(scope: EvaluationScope) -> bool:
    return scope in (EvaluationScope.GENERATION, EvaluationScope.FULL)


def _run_response(outcome: EvaluationOutcome) -> RunResponse:
    return RunResponse(
        run_id=outcome.report.run_id,
        passed=outcome.gate.passed,
        report=outcome.report.as_dict(),
        regression=outcome.regression.as_dict() if outcome.regression else None,
        quality_gate=outcome.gate.as_dict(),
    )


async def _execute(payload: EvaluationRunRequest, service: EvaluationService) -> EvaluationOutcome:
    dataset = _dataset(payload.dataset_size, payload.dataset_seed, payload.golden_dataset_json)
    return await service.run(
        dataset,
        institution_id=payload.institution_id,
        scope=payload.scope,
        build_label=payload.build_label,
        compare_baseline=payload.compare_baseline,
        concurrency=payload.concurrency,
    )


# --- endpoints --------------------------------------------------------------


@router.post("/run", response_model=RunResponse)
async def run(
    payload: EvaluationRunRequest,
    _actor: AdminActor,
    session: SessionDep,
    session_factory: SessionFactoryDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
    llm: LLMProviderDep,
) -> RunResponse:
    if _needs_llm(payload.scope) and llm is None:
        raise AppError(
            "This scope requires grounded generation to be enabled.",
            code="generation_unavailable",
            status_code=503,
        )
    service = _service(session, session_factory, settings, embedder, reranker, llm)
    return _run_response(await _execute(payload, service))


@router.post("/regression", response_model=RunResponse)
async def regression(
    payload: EvaluationRunRequest,
    _actor: AdminActor,
    session: SessionDep,
    session_factory: SessionFactoryDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
    llm: LLMProviderDep,
) -> RunResponse:
    if _needs_llm(payload.scope) and llm is None:
        raise AppError(
            "This scope requires grounded generation to be enabled.",
            code="generation_unavailable",
            status_code=503,
        )
    payload = payload.model_copy(update={"compare_baseline": True})
    service = _service(session, session_factory, settings, embedder, reranker, llm)
    return _run_response(await _execute(payload, service))


@router.post("/golden", response_model=GoldenResponse)
async def golden(payload: GoldenRequest, _actor: AdminActor) -> GoldenResponse:
    service = GoldenDatasetService()
    dataset = (
        service.load(payload.golden_dataset_json)
        if payload.golden_dataset_json
        else service.generate(
            payload.size, seed=payload.seed, name=payload.name, version=payload.version
        )
    )
    return GoldenResponse(
        name=dataset.name,
        version=dataset.version,
        checksum=dataset.checksum,
        case_count=len(dataset.cases),
    )


@router.get("/history", response_model=HistoryResponse)
async def history(_actor: AdminActor, session: SessionDep) -> HistoryResponse:
    from app.repositories.evaluation import EvaluationRepository

    runs = await EvaluationRepository(session).list_recent(limit=50)
    return HistoryResponse(
        runs=[
            HistoryItem(
                run_id=str(r.id),
                created_at=r.created_at.isoformat(),
                build_label=r.build_label,
                scope=r.scope,
                passed=r.passed,
                governance_accuracy=r.governance_accuracy,
                hallucination_rate=r.hallucination_rate,
                citation_accuracy=r.citation_accuracy,
            )
            for r in runs
        ]
    )


@router.get("/report/{run_id}")
async def report(run_id: uuid.UUID, _actor: AdminActor, session: SessionDep) -> dict:
    from app.repositories.evaluation import EvaluationRepository

    run = await EvaluationRepository(session).get(run_id)
    if run is None:
        raise NotFoundError("Evaluation run not found.")
    return run.report
