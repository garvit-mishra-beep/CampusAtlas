"""Cross-encoder reranking endpoints (`/api/v1/reranking`) — brief §13.

Thin handlers: build the domain `RerankRequest` (a retrieval request plus rerank
overrides), delegate to `HybridRerankingService`, serialize the reranked set. No
ranking logic here. Explainability is default-on — every candidate carries its
before/after provenance; `/explain` returns that provenance without the evidence
payload (admin audit view); `/debug` exposes the original vs reranked ordering
and the promotions/demotions (admin).

Reranking runs in the API process (query-time), so these handlers require the
`[embedding]` extra when `RERANKING_ENABLED` — mirroring Phase 5 query embedding.
When disabled, every endpoint still works and returns the Hybrid ordering marked
`reranked=false` (rule #6).
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import AdminActor, CurrentActor
from app.api.v1.retrieval import GovernanceDecisionSchema, RetrievalSearchRequest
from app.core.config import Settings
from app.core.dependencies import (
    EmbeddingProviderDep,
    RerankerProviderDep,
    SessionDep,
    SettingsDep,
)
from app.core.redis import get_redis
from app.embedding.provider import EmbeddingProvider
from app.reranking.provider import CrossEncoderProvider
from app.reranking.types import RerankCandidate, RerankRequest, RerankResult
from app.services.hybrid_reranking_service import HybridRerankingService

router = APIRouter(prefix="/reranking", tags=["reranking"])


# --- request / response schemas ---------------------------------------------


class RerankSearchRequest(RetrievalSearchRequest):
    """A retrieval request plus reranking overrides."""

    rerank_top_k: int | None = Field(default=None, ge=1, le=200)
    max_candidates: int | None = Field(default=None, ge=1, le=200)
    min_confidence: float | None = Field(default=None, ge=0.0, le=1.0)

    def to_rerank_domain(self) -> RerankRequest:
        return RerankRequest(
            retrieval=self.to_domain(),
            top_k=self.rerank_top_k,
            max_candidates=self.max_candidates,
            min_confidence=self.min_confidence,
        )


class RerankTimingsSchema(BaseModel):
    prepare_ms: int
    inference_ms: int
    calibration_ms: int
    dedup_ms: int
    diversity_ms: int
    validation_ms: int
    total_ms: int


class RerankedCandidateSchema(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_version_id: uuid.UUID
    section_path: str
    section_heading: str | None
    heading_path: list[str]
    content: str
    page_start: int | None
    page_end: int | None
    # reranking provenance (brief §9)
    final_rank: int
    original_rank: int
    rank_change: int
    cross_encoder_score: float
    confidence: float
    promoted: bool
    demoted: bool
    reranking_reason: str
    suppressed_duplicates: list[str]
    # retrieval provenance (carried through unchanged)
    rrf_score: float
    dense_rank: int | None
    sparse_rank: int | None
    source_legs: list[str]
    governance: GovernanceDecisionSchema | None

    @classmethod
    def from_rerank(cls, rc: RerankCandidate) -> RerankedCandidateSchema:
        chunk = rc.chunk
        gov = rc.candidate.governance
        return cls(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            document_version_id=chunk.document_version_id,
            section_path=chunk.section_path,
            section_heading=chunk.section_heading,
            heading_path=chunk.heading_path,
            content=chunk.content,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            final_rank=rc.final_rank,
            original_rank=rc.original_rank,
            rank_change=rc.rank_change,
            cross_encoder_score=rc.cross_encoder_score,
            confidence=rc.confidence,
            promoted=rc.promoted,
            demoted=rc.demoted,
            reranking_reason=rc.reason,
            suppressed_duplicates=rc.suppressed_duplicates,
            rrf_score=rc.original_rrf_score,
            dense_rank=rc.candidate.dense_rank,
            sparse_rank=rc.candidate.sparse_rank,
            source_legs=rc.candidate.source_legs,
            governance=_governance(gov),
        )


class RerankSearchResponse(BaseModel):
    query: str
    model: str
    reranked: bool
    fallback_reason: str | None
    candidate_count: int
    candidates: list[RerankedCandidateSchema]
    duplicates_removed: int
    dropped_below_confidence: int
    over_budget: bool
    timings: RerankTimingsSchema


class RerankExplanationSchema(BaseModel):
    """Ranking provenance without the evidence payload (brief §9, audit view)."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    section_path: str
    original_rank: int
    original_rrf_score: float
    cross_encoder_score: float
    confidence: float
    final_rank: int
    rank_change: int
    why: str
    governance: GovernanceDecisionSchema | None


class RerankExplainResponse(BaseModel):
    query: str
    model: str
    reranked: bool
    candidate_count: int
    explanations: list[RerankExplanationSchema]


class OrderingEntry(BaseModel):
    chunk_id: str
    rank: int
    score: float


class RerankDebugResponse(BaseModel):
    query: str
    model: str
    reranked: bool
    fallback_reason: str | None
    timings: RerankTimingsSchema
    promotions: int
    demotions: int
    duplicates_removed: int
    dropped_below_confidence: int
    original_ordering: list[OrderingEntry]
    reranked_ordering: list[OrderingEntry]
    candidates: list[RerankedCandidateSchema]


# --- helpers ----------------------------------------------------------------


def _governance(gov: Any) -> GovernanceDecisionSchema | None:
    if gov is None:
        return None
    return GovernanceDecisionSchema(
        active=gov.active,
        institution_id=gov.institution_id,
        effective_date=gov.effective_date,
        lifecycle_status=gov.lifecycle_status,
        reason=gov.reason,
    )


def _timings(result: RerankResult) -> RerankTimingsSchema:
    t = result.timings
    return RerankTimingsSchema(
        prepare_ms=t.prepare_ms,
        inference_ms=t.inference_ms,
        calibration_ms=t.calibration_ms,
        dedup_ms=t.dedup_ms,
        diversity_ms=t.diversity_ms,
        validation_ms=t.validation_ms,
        total_ms=t.total_ms,
    )


async def _run(
    payload: RerankSearchRequest,
    session: AsyncSession,
    settings: Settings,
    embedder: EmbeddingProvider,
    reranker: CrossEncoderProvider,
) -> RerankResult:
    redis = get_redis() if settings.retrieval.cache_enabled else None
    service = HybridRerankingService(
        session,
        settings=settings,
        embedding_provider=embedder,
        reranker_provider=reranker,
        redis=redis,
    )
    return await service.rerank(payload.to_rerank_domain())


# --- endpoints --------------------------------------------------------------


@router.post("/rerank", response_model=RerankSearchResponse)
async def rerank(
    payload: RerankSearchRequest,
    _actor: CurrentActor,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
) -> RerankSearchResponse:
    result = await _run(payload, session, settings, embedder, reranker)
    return RerankSearchResponse(
        query=result.query,
        model=result.model,
        reranked=result.reranked,
        fallback_reason=result.fallback_reason,
        candidate_count=len(result.candidates),
        candidates=[RerankedCandidateSchema.from_rerank(c) for c in result.candidates],
        duplicates_removed=result.duplicates_removed,
        dropped_below_confidence=result.dropped_below_confidence,
        over_budget=result.over_budget,
        timings=_timings(result),
    )


@router.post("/explain", response_model=RerankExplainResponse)
async def explain(
    payload: RerankSearchRequest,
    _actor: AdminActor,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
) -> RerankExplainResponse:
    result = await _run(payload, session, settings, embedder, reranker)
    explanations = [
        RerankExplanationSchema(
            chunk_id=c.chunk.id,
            document_id=c.chunk.document_id,
            section_path=c.chunk.section_path,
            original_rank=c.original_rank,
            original_rrf_score=c.original_rrf_score,
            cross_encoder_score=c.cross_encoder_score,
            confidence=c.confidence,
            final_rank=c.final_rank,
            rank_change=c.rank_change,
            why=c.reason,
            governance=_governance(c.candidate.governance),
        )
        for c in result.candidates
    ]
    return RerankExplainResponse(
        query=result.query,
        model=result.model,
        reranked=result.reranked,
        candidate_count=len(explanations),
        explanations=explanations,
    )


@router.post("/debug", response_model=RerankDebugResponse)
async def debug(
    payload: RerankSearchRequest,
    _actor: AdminActor,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
) -> RerankDebugResponse:
    result = await _run(payload, session, settings, embedder, reranker)
    original = [
        OrderingEntry(chunk_id=str(c.chunk.id), rank=c.final_rank, score=c.rrf_score)
        for c in result.retrieval.candidates
    ]
    reranked_order = [
        OrderingEntry(chunk_id=str(c.chunk.id), rank=c.final_rank, score=c.cross_encoder_score)
        for c in result.candidates
    ]
    return RerankDebugResponse(
        query=result.query,
        model=result.model,
        reranked=result.reranked,
        fallback_reason=result.fallback_reason,
        timings=_timings(result),
        promotions=result.promotions,
        demotions=result.demotions,
        duplicates_removed=result.duplicates_removed,
        dropped_below_confidence=result.dropped_below_confidence,
        original_ordering=original,
        reranked_ordering=reranked_order,
        candidates=[RerankedCandidateSchema.from_rerank(c) for c in result.candidates],
    )
