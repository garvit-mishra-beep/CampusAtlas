"""Grounded-generation endpoints (`/api/v1/chat`) — brief §14.

Thin handlers: build the domain `ChatRequest` (a context request plus language +
mode), delegate to `ChatService`, serialize the grounded response. No generation
logic here. `/chat` returns the validated answer; `/chat/stream` streams
citation-safe chunks; `/chat/debug` and `/chat/explain` (admin) expose grounding,
validation, and prompt metadata — never secrets.

When generation is disabled/unconfigured the provider dependency is None and the
endpoints return 503 (distinct from the "no evidence" refusal).
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.context import CitationSchema, ContextBuildRequest
from app.api.v1.dependencies import AdminActor, CurrentActor
from app.core.config import Settings
from app.core.dependencies import (
    EmbeddingProviderDep,
    LLMProviderDep,
    RerankerProviderDep,
    SessionDep,
    SettingsDep,
)
from app.core.exceptions import AppError
from app.core.redis import get_redis
from app.embedding.provider import EmbeddingProvider
from app.generation.provider import LLMProvider
from app.generation.types import ChatRequest, GroundedResponse, Language, ResponseMode
from app.reranking.provider import CrossEncoderProvider
from app.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["chat"])


# --- request / response schemas ---------------------------------------------


class ChatApiRequest(ContextBuildRequest):
    language: Language = Language.EN
    mode: ResponseMode = ResponseMode.ANSWER

    def to_chat_domain(self) -> ChatRequest:
        return ChatRequest(context=self.to_context_domain(), language=self.language, mode=self.mode)


class ChatResponse(BaseModel):
    query: str
    answer: str
    refused: bool
    language: Language
    mode: ResponseMode
    citations: list[CitationSchema]
    grounding_score: float
    provider: str
    model: str
    prompt_version: str
    prompt_tokens: int
    completion_tokens: int
    generation_ms: int
    retries: int
    fallback_reason: str | None
    diagnostics: dict[str, Any] | None = None


class SentenceSchema(BaseModel):
    sentence: str
    status: str
    overlap: float
    cited_blocks: list[int]
    reason: str


class GroundingSchema(BaseModel):
    grounding_score: float
    grounded: int
    ambiguous: int
    unsupported: int
    passed: bool
    sentences: list[SentenceSchema]


class ValidationSchema(BaseModel):
    passed: bool
    citations_present: bool
    grounding_passed: bool
    no_fabricated_citations: bool
    language_valid: bool
    formatting_valid: bool
    reasons: list[str]


class ChatExplainResponse(BaseModel):
    query: str
    refused: bool
    provider: str
    model: str
    prompt_version: str
    grounding: GroundingSchema | None
    validation: ValidationSchema | None
    citations: list[CitationSchema]


class ChatDebugResponse(BaseModel):
    query: str
    answer: str
    refused: bool
    provider: str
    model: str
    prompt_version: str
    context_block_count: int
    context_sufficient: bool
    grounding: GroundingSchema | None
    validation: ValidationSchema | None
    citations: list[CitationSchema]


# --- helpers ----------------------------------------------------------------


def _require_provider(provider: LLMProvider | None) -> LLMProvider:
    if provider is None:
        raise AppError(
            "Grounded generation is not enabled or configured.",
            code="generation_unavailable",
            status_code=503,
        )
    return provider


def _service(
    session: AsyncSession,
    settings: Settings,
    embedder: EmbeddingProvider,
    reranker: CrossEncoderProvider,
    llm: LLMProvider,
) -> ChatService:
    redis = get_redis() if settings.retrieval.cache_enabled else None
    return ChatService(
        session,
        settings=settings,
        embedding_provider=embedder,
        reranker_provider=reranker,
        llm_provider=llm,
        redis=redis,
    )


def _grounding(response: GroundedResponse) -> GroundingSchema | None:
    g = response.grounding
    if g is None:
        return None
    return GroundingSchema(
        grounding_score=g.grounding_score,
        grounded=g.grounded,
        ambiguous=g.ambiguous,
        unsupported=g.unsupported,
        passed=g.passed,
        sentences=[
            SentenceSchema(
                sentence=s.sentence,
                status=s.status.value,
                overlap=round(s.overlap, 4),
                cited_blocks=s.cited_blocks,
                reason=s.reason,
            )
            for s in g.sentences
        ],
    )


def _validation(response: GroundedResponse) -> ValidationSchema | None:
    v = response.validation
    if v is None:
        return None
    return ValidationSchema(
        passed=v.passed,
        citations_present=v.citations_present,
        grounding_passed=v.grounding_passed,
        no_fabricated_citations=v.no_fabricated_citations,
        language_valid=v.language_valid,
        formatting_valid=v.formatting_valid,
        reasons=v.reasons,
    )


def _citations(response: GroundedResponse) -> list[CitationSchema]:
    return [CitationSchema.of(c) for c in response.citations]


# --- endpoints --------------------------------------------------------------


@router.post("", response_model=ChatResponse)
async def chat(
    payload: ChatApiRequest,
    _actor: CurrentActor,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
    llm: LLMProviderDep,
) -> ChatResponse:
    provider = _require_provider(llm)
    response = await _service(session, settings, embedder, reranker, provider).answer(
        payload.to_chat_domain()
    )
    return ChatResponse(
        query=response.query,
        answer=response.answer,
        refused=response.refused,
        language=response.language,
        mode=response.mode,
        citations=_citations(response),
        grounding_score=response.grounding_score,
        provider=response.provider,
        model=response.model,
        prompt_version=response.prompt_version,
        prompt_tokens=response.prompt_tokens,
        completion_tokens=response.completion_tokens,
        generation_ms=response.generation_ms,
        retries=response.retries,
        fallback_reason=response.fallback_reason,
        diagnostics=response.diagnostics,
    )


@router.post("/stream")
async def chat_stream(
    payload: ChatApiRequest,
    _actor: CurrentActor,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
    llm: LLMProviderDep,
) -> StreamingResponse:
    provider = _require_provider(llm)
    service = _service(session, settings, embedder, reranker, provider)
    return StreamingResponse(
        service.stream(payload.to_chat_domain()), media_type="text/plain; charset=utf-8"
    )


@router.post("/explain", response_model=ChatExplainResponse)
async def chat_explain(
    payload: ChatApiRequest,
    _actor: AdminActor,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
    llm: LLMProviderDep,
) -> ChatExplainResponse:
    provider = _require_provider(llm)
    response = await _service(session, settings, embedder, reranker, provider).answer(
        payload.to_chat_domain()
    )
    return ChatExplainResponse(
        query=response.query,
        refused=response.refused,
        provider=response.provider,
        model=response.model,
        prompt_version=response.prompt_version,
        grounding=_grounding(response),
        validation=_validation(response),
        citations=_citations(response),
    )


@router.post("/debug", response_model=ChatDebugResponse)
async def chat_debug(
    payload: ChatApiRequest,
    _actor: AdminActor,
    session: SessionDep,
    settings: SettingsDep,
    embedder: EmbeddingProviderDep,
    reranker: RerankerProviderDep,
    llm: LLMProviderDep,
) -> ChatDebugResponse:
    provider = _require_provider(llm)
    response = await _service(session, settings, embedder, reranker, provider).answer(
        payload.to_chat_domain()
    )
    return ChatDebugResponse(
        query=response.query,
        answer=response.answer,
        refused=response.refused,
        provider=response.provider,
        model=response.model,
        prompt_version=response.prompt_version,
        context_block_count=len(response.package.blocks),
        context_sufficient=response.package.sufficient,
        grounding=_grounding(response),
        validation=_validation(response),
        citations=_citations(response),
    )
