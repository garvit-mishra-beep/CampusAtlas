"""Hybrid-retrieval endpoints (`/api/v1/retrieval`) — brief §12.

Thin handlers: build the domain `RetrievalRequest`, delegate to
`HybridRetrievalService`, serialize the ranked candidate set. No retrieval logic
here. Explainability is default-on (every candidate carries its provenance);
`/debug` additionally exposes the raw per-leg internals; `/explain` returns the
ranking provenance without the evidence payload, for auditing decisions.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import AdminActor, CurrentActor
from app.core.config import Settings
from app.core.dependencies import EmbeddingProviderDep, SessionDep, SettingsDep
from app.core.redis import get_redis
from app.embedding.provider import EmbeddingProvider
from app.models.enums import ChunkType, SourceType
from app.retrieval.types import (
    MetadataFilter,
    RetrievalCandidate,
    RetrievalRequest,
    RetrievalResult,
)
from app.services.hybrid_retrieval_service import HybridRetrievalService

router = APIRouter(prefix="/retrieval", tags=["retrieval"])


# --- request / response schemas ---------------------------------------------


class MetadataFilterSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    department: str | None = None
    document_type: SourceType | None = None
    language: str | None = None
    source_priority: int | None = Field(default=None, ge=1, le=5)
    academic_year: str | None = None  # reserved (no schema yet)
    campus: str | None = None  # reserved (no schema yet)

    def to_domain(self) -> MetadataFilter:
        return MetadataFilter(
            department=self.department,
            document_type=self.document_type,
            language=self.language,
            source_priority=self.source_priority,
            academic_year=self.academic_year,
            campus=self.campus,
        )


class RetrievalSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=2000)
    institution_id: uuid.UUID
    filters: MetadataFilterSchema = Field(default_factory=MetadataFilterSchema)
    candidate_limit: int | None = Field(default=None, ge=1, le=200)
    dense_top_k: int | None = Field(default=None, ge=1, le=1000)
    sparse_top_k: int | None = Field(default=None, ge=1, le=1000)
    rrf_k: int | None = Field(default=None, ge=1, le=1000)
    similarity_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    as_of: datetime | None = None

    def to_domain(self) -> RetrievalRequest:
        return RetrievalRequest(
            query=self.query,
            institution_id=self.institution_id,
            filters=self.filters.to_domain(),
            candidate_limit=self.candidate_limit,
            dense_top_k=self.dense_top_k,
            sparse_top_k=self.sparse_top_k,
            rrf_k=self.rrf_k,
            similarity_threshold=self.similarity_threshold,
            as_of=self.as_of,
        )


class GovernanceDecisionSchema(BaseModel):
    active: bool
    institution_id: uuid.UUID
    effective_date: datetime
    lifecycle_status: str
    reason: str


class Timings(BaseModel):
    total_ms: int
    dense_ms: int
    sparse_ms: int
    fusion_ms: int
    validation_ms: int


class CandidateSchema(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_version_id: uuid.UUID
    section_path: str
    section_heading: str | None
    heading_path: list[str]
    chunk_type: ChunkType
    content: str
    page_start: int | None
    page_end: int | None
    final_rank: int
    rrf_score: float
    dense_rank: int | None
    dense_score: float | None
    sparse_rank: int | None
    sparse_score: float | None
    source_legs: list[str]
    governance: GovernanceDecisionSchema | None
    filters_applied: dict[str, Any]
    reason: str

    @classmethod
    def from_candidate(cls, candidate: RetrievalCandidate) -> CandidateSchema:
        chunk = candidate.chunk
        gov = candidate.governance
        return cls(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            document_version_id=chunk.document_version_id,
            section_path=chunk.section_path,
            section_heading=chunk.section_heading,
            heading_path=chunk.heading_path,
            chunk_type=chunk.chunk_type,
            content=chunk.content,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            final_rank=candidate.final_rank,
            rrf_score=candidate.rrf_score,
            dense_rank=candidate.dense_rank,
            dense_score=candidate.dense_score,
            sparse_rank=candidate.sparse_rank,
            sparse_score=candidate.sparse_score,
            source_legs=candidate.source_legs,
            governance=(
                GovernanceDecisionSchema(
                    active=gov.active,
                    institution_id=gov.institution_id,
                    effective_date=gov.effective_date,
                    lifecycle_status=gov.lifecycle_status,
                    reason=gov.reason,
                )
                if gov
                else None
            ),
            filters_applied=candidate.filters_applied,
            reason=candidate.reason,
        )


class RetrievalSearchResponse(BaseModel):
    query: str
    candidate_count: int
    candidates: list[CandidateSchema]
    degraded: bool
    cache_hit: bool
    timings: Timings
    reserved_filters_ignored: list[str]


class ExplanationSchema(BaseModel):
    """Ranking provenance without the evidence payload (audit view)."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    section_path: str
    final_rank: int
    rrf_score: float
    source_rankings: dict[str, Any]
    governance: GovernanceDecisionSchema | None
    filters_applied: dict[str, Any]
    reason: str


class RetrievalExplainResponse(BaseModel):
    query: str
    candidate_count: int
    explanations: list[ExplanationSchema]
    reserved_filters_ignored: list[str]


class LegHitSchema(BaseModel):
    chunk_id: str
    score: float
    rank: int


class DroppedSchema(BaseModel):
    chunk_id: str
    reason: str


class RetrievalDebugResponse(BaseModel):
    query: str
    timings: Timings
    degraded: bool
    cache_hit: bool
    dense_leg: list[LegHitSchema]
    sparse_leg: list[LegHitSchema]
    dropped: list[DroppedSchema]
    candidates: list[CandidateSchema]


# --- helpers ----------------------------------------------------------------


def _timings(result: RetrievalResult) -> Timings:
    return Timings(
        total_ms=result.total_duration_ms,
        dense_ms=result.dense.duration_ms,
        sparse_ms=result.sparse.duration_ms,
        fusion_ms=result.fusion_duration_ms,
        validation_ms=result.validation_duration_ms,
    )


async def _run(
    payload: RetrievalSearchRequest,
    session: AsyncSession,
    settings: Settings,
    provider: EmbeddingProvider,
) -> RetrievalResult:
    redis = get_redis() if settings.retrieval.cache_enabled else None
    service = HybridRetrievalService(session, settings=settings, provider=provider, redis=redis)
    return await service.retrieve(payload.to_domain())


# --- endpoints --------------------------------------------------------------


@router.post("/search", response_model=RetrievalSearchResponse)
async def search(
    payload: RetrievalSearchRequest,
    _actor: CurrentActor,
    session: SessionDep,
    settings: SettingsDep,
    provider: EmbeddingProviderDep,
) -> RetrievalSearchResponse:
    result = await _run(payload, session, settings, provider)
    return RetrievalSearchResponse(
        query=result.query,
        candidate_count=len(result.candidates),
        candidates=[CandidateSchema.from_candidate(c) for c in result.candidates],
        degraded=result.degraded,
        cache_hit=result.cache_hit,
        timings=_timings(result),
        reserved_filters_ignored=result.reserved_filters_ignored,
    )


@router.post("/explain", response_model=RetrievalExplainResponse)
async def explain(
    payload: RetrievalSearchRequest,
    _actor: AdminActor,
    session: SessionDep,
    settings: SettingsDep,
    provider: EmbeddingProviderDep,
) -> RetrievalExplainResponse:
    result = await _run(payload, session, settings, provider)
    explanations = [
        ExplanationSchema(
            chunk_id=c.chunk.id,
            document_id=c.chunk.document_id,
            section_path=c.chunk.section_path,
            final_rank=c.final_rank,
            rrf_score=c.rrf_score,
            source_rankings={
                "dense": {"rank": c.dense_rank, "score": c.dense_score},
                "sparse": {"rank": c.sparse_rank, "score": c.sparse_score},
            },
            governance=(
                GovernanceDecisionSchema(
                    active=c.governance.active,
                    institution_id=c.governance.institution_id,
                    effective_date=c.governance.effective_date,
                    lifecycle_status=c.governance.lifecycle_status,
                    reason=c.governance.reason,
                )
                if c.governance
                else None
            ),
            filters_applied=c.filters_applied,
            reason=c.reason,
        )
        for c in result.candidates
    ]
    return RetrievalExplainResponse(
        query=result.query,
        candidate_count=len(explanations),
        explanations=explanations,
        reserved_filters_ignored=result.reserved_filters_ignored,
    )


@router.post("/debug", response_model=RetrievalDebugResponse)
async def debug(
    payload: RetrievalSearchRequest,
    _actor: AdminActor,
    session: SessionDep,
    settings: SettingsDep,
    provider: EmbeddingProviderDep,
) -> RetrievalDebugResponse:
    result = await _run(payload, session, settings, provider)
    return RetrievalDebugResponse(
        query=result.query,
        timings=_timings(result),
        degraded=result.degraded,
        cache_hit=result.cache_hit,
        dense_leg=[
            LegHitSchema(chunk_id=cid, score=score, rank=rank)
            for cid, score, rank in result.dense_debug
        ],
        sparse_leg=[
            LegHitSchema(chunk_id=cid, score=score, rank=rank)
            for cid, score, rank in result.sparse_debug
        ],
        dropped=[
            DroppedSchema(chunk_id=cid, reason=reason) for cid, reason in result.dropped_debug
        ],
        candidates=[CandidateSchema.from_candidate(c) for c in result.candidates],
    )
