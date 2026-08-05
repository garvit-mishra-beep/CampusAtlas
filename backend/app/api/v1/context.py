"""Context Assembly endpoints (`/api/v1/context`) — brief §17.

Thin handlers: build the domain `ContextRequest` (a reranking request plus context
overrides), delegate to `ContextAssemblyService`, serialize the package. No
assembly logic here. `/build` returns the full package (evidence included);
`/explain` returns the assembly provenance without the evidence text (admin audit);
`/debug` exposes the reranked-vs-assembled evidence, token allocation, and the
full decision trace (admin).
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import AdminActor, CurrentActor
from app.api.v1.reranking import RerankSearchRequest
from app.context.types import (
    AssemblyDecision,
    Citation,
    ContextPackage,
    ContextRequest,
    EvidenceBlock,
)
from app.core.config import Settings
from app.core.dependencies import (
    EmbeddingProviderDep,
    RerankerProviderDep,
    SessionDep,
    SettingsDep,
)
from app.core.redis import get_redis
from app.embedding.provider import EmbeddingProvider
from app.models.enums import ChunkType
from app.reranking.provider import CrossEncoderProvider
from app.services.context_assembly_service import ContextAssemblyService

router = APIRouter(prefix="/context", tags=["context"])


# --- request / response schemas ---------------------------------------------


class ContextBuildRequest(RerankSearchRequest):
    """A reranking request plus context-assembly overrides."""

    token_budget: int | None = Field(default=None, ge=256, le=32_000)
    ordering_strategy: str | None = Field(default=None, pattern="^(rerank|document)$")

    def to_context_domain(self) -> ContextRequest:
        return ContextRequest(
            rerank=self.to_rerank_domain(),
            token_budget=self.token_budget,
            ordering_strategy=self.ordering_strategy,
        )


class CitationSchema(BaseModel):
    chunk_id: str
    document_id: str
    document_version_id: str
    section_path: str
    section_heading: str | None
    heading_path: list[str]
    page_start: int | None
    page_end: int | None
    document_title: str | None
    version_number: int | None

    @classmethod
    def of(cls, c: Citation) -> CitationSchema:
        return cls(
            chunk_id=c.chunk_id,
            document_id=c.document_id,
            document_version_id=c.document_version_id,
            section_path=c.section_path,
            section_heading=c.section_heading,
            heading_path=c.heading_path,
            page_start=c.page_start,
            page_end=c.page_end,
            document_title=c.document_title,
            version_number=c.version_number,
        )


class ContextBlockSchema(BaseModel):
    chunk_id: str
    role: ChunkType
    origin: str
    rerank_rank: int
    cross_encoder_score: float
    group_id: int | None
    token_count: int
    merged_chunk_ids: list[str]
    citations: list[CitationSchema]
    text: str | None = None

    @classmethod
    def of(cls, b: EvidenceBlock, *, include_text: bool) -> ContextBlockSchema:
        return cls(
            chunk_id=str(b.chunk_id),
            role=b.role,
            origin=b.origin.value,
            rerank_rank=b.rerank_rank,
            cross_encoder_score=b.cross_encoder_score,
            group_id=b.group_id,
            token_count=b.token_count,
            merged_chunk_ids=b.merged_chunk_ids,
            citations=[CitationSchema.of(c) for c in b.citations],
            text=b.text if include_text else None,
        )


class TimingsSchema(BaseModel):
    validation_ms: int
    expansion_ms: int
    reconstruction_ms: int
    dedup_ms: int
    compression_ms: int
    budget_ms: int
    ordering_ms: int
    total_ms: int


class CountsSchema(BaseModel):
    retrieved: int
    expanded: int
    removed: int
    compressed: int
    tables_reconstructed: int
    lists_reconstructed: int
    dropped_over_budget: int


class DecisionSchema(BaseModel):
    stage: str
    action: str
    detail: str
    chunk_id: str | None


class ContextBuildResponse(BaseModel):
    query: str
    sufficient: bool
    confidence: float
    token_count: int
    token_budget: int
    budget_utilization: float
    over_budget: bool
    block_count: int
    citation_coverage: float
    counts: CountsSchema
    blocks: list[ContextBlockSchema]
    timings: TimingsSchema


class ContextExplainResponse(BaseModel):
    query: str
    sufficient: bool
    confidence: float
    block_count: int
    citation_coverage: float
    counts: CountsSchema
    blocks: list[ContextBlockSchema]  # no evidence text
    trace: list[DecisionSchema]


class OrderingEntry(BaseModel):
    chunk_id: str
    rerank_rank: int
    cross_encoder_score: float


class ContextDebugResponse(BaseModel):
    query: str
    sufficient: bool
    reranked_evidence: list[OrderingEntry]
    assembled_order: list[OrderingEntry]
    token_count: int
    token_budget: int
    dropped_over_budget: int
    counts: CountsSchema
    trace: list[DecisionSchema]
    blocks: list[ContextBlockSchema]


# --- helpers ----------------------------------------------------------------


def _counts(p: ContextPackage) -> CountsSchema:
    return CountsSchema(
        retrieved=p.retrieved_count,
        expanded=p.expanded_count,
        removed=p.removed_count,
        compressed=p.compressed_count,
        tables_reconstructed=p.tables_reconstructed,
        lists_reconstructed=p.lists_reconstructed,
        dropped_over_budget=p.dropped_over_budget,
    )


def _timings(p: ContextPackage) -> TimingsSchema:
    t = p.timings
    return TimingsSchema(
        validation_ms=t.validation_ms,
        expansion_ms=t.expansion_ms,
        reconstruction_ms=t.reconstruction_ms,
        dedup_ms=t.dedup_ms,
        compression_ms=t.compression_ms,
        budget_ms=t.budget_ms,
        ordering_ms=t.ordering_ms,
        total_ms=t.total_ms,
    )


def _decisions(decisions: list[AssemblyDecision]) -> list[DecisionSchema]:
    return [
        DecisionSchema(stage=d.stage, action=d.action, detail=d.detail, chunk_id=d.chunk_id)
        for d in decisions
    ]


async def _run(
    payload: ContextBuildRequest,
    session: AsyncSession,
    settings: Settings,
    embedder: EmbeddingProvider,
    reranker: CrossEncoderProvider,
) -> ContextPackage:
    redis = get_redis() if settings.retrieval.cache_enabled else None
    service = ContextAssemblyService(
        session,
        settings=settings,
        embedding_provider=embedder,
        reranker_provider=reranker,
        redis=redis,
    )
    return await service.build(payload.to_context_domain())


# --- endpoints --------------------------------------------------------------


@router.post("/build", response_model=ContextBuildResponse)
async def build(
    payload: ContextBuildRequest,
    _actor: CurrentActor,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
) -> ContextBuildResponse:
    p = await _run(payload, session, settings, embedder, reranker)
    return ContextBuildResponse(
        query=p.query,
        sufficient=p.sufficient,
        confidence=p.confidence,
        token_count=p.token_count,
        token_budget=p.token_budget,
        budget_utilization=p.budget_utilization,
        over_budget=p.over_budget,
        block_count=len(p.blocks),
        citation_coverage=p.citation_coverage,
        counts=_counts(p),
        blocks=[ContextBlockSchema.of(b, include_text=True) for b in p.blocks],
        timings=_timings(p),
    )


@router.post("/explain", response_model=ContextExplainResponse)
async def explain(
    payload: ContextBuildRequest,
    _actor: AdminActor,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
) -> ContextExplainResponse:
    p = await _run(payload, session, settings, embedder, reranker)
    return ContextExplainResponse(
        query=p.query,
        sufficient=p.sufficient,
        confidence=p.confidence,
        block_count=len(p.blocks),
        citation_coverage=p.citation_coverage,
        counts=_counts(p),
        blocks=[ContextBlockSchema.of(b, include_text=False) for b in p.blocks],
        trace=_decisions(p.trace),
    )


@router.post("/debug", response_model=ContextDebugResponse)
async def debug(
    payload: ContextBuildRequest,
    _actor: AdminActor,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
) -> ContextDebugResponse:
    p = await _run(payload, session, settings, embedder, reranker)
    reranked = [
        OrderingEntry(
            chunk_id=str(c.chunk.id),
            rerank_rank=c.final_rank,
            cross_encoder_score=c.cross_encoder_score,
        )
        for c in p.rerank.candidates
    ]
    assembled = [
        OrderingEntry(
            chunk_id=str(b.chunk_id),
            rerank_rank=b.rerank_rank,
            cross_encoder_score=b.cross_encoder_score,
        )
        for b in p.blocks
    ]
    return ContextDebugResponse(
        query=p.query,
        sufficient=p.sufficient,
        reranked_evidence=reranked,
        assembled_order=assembled,
        token_count=p.token_count,
        token_budget=p.token_budget,
        dropped_over_budget=p.dropped_over_budget,
        counts=_counts(p),
        trace=_decisions(p.trace),
        blocks=[ContextBlockSchema.of(b, include_text=True) for b in p.blocks],
    )
