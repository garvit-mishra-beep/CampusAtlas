"""Dependency-injection wiring for API handlers.

Centralizes the `Annotated[..., Depends(...)]` aliases so route signatures stay
readable and every handler resolves its collaborators (settings, DB session,
Redis) through FastAPI's DI container rather than importing globals. This is the
seam later phases hang services/repositories off of — a handler will depend on a
service, which depends on `SessionDep`, never on a raw engine.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from arq.connections import ArqRedis
from fastapi import Depends
from minio import Minio
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.arq import get_arq_pool
from app.core.config import Settings, get_settings
from app.core.redis import get_redis
from app.core.storage import get_storage_client
from app.db.session import get_session
from app.embedding.provider import EmbeddingProvider
from app.generation.provider import LLMProvider
from app.reranking.provider import CrossEncoderProvider


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """The app's session factory, for components that create their own sessions
    (e.g. the evaluation runner, which needs one session per case for safe
    concurrency). Overridden in tests to point at the in-memory database."""
    from app.db.session import get_sessionmaker

    return get_sessionmaker()


SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
SessionFactoryDep = Annotated["async_sessionmaker[AsyncSession]", Depends(get_session_factory)]
RedisDep = Annotated[Redis, Depends(get_redis)]
StorageDep = Annotated[Minio, Depends(get_storage_client)]
ArqDep = Annotated[ArqRedis, Depends(get_arq_pool)]


@lru_cache(maxsize=1)
def get_embedding_provider() -> EmbeddingProvider:
    """Process-wide embedding provider for query embedding (Phase 5 retrieval).

    Cached so BGE-M3's weights load once, not per request. Constructing the
    provider is cheap (weights load lazily on first embed). Retrieval in the API
    process therefore requires the `[embedding]` extra installed (ADR-006); it is
    overridden with a fake in tests. The factory import is local so importing
    this module never drags in the ML stack.
    """
    from app.embedding.factory import create_embedding_provider

    return create_embedding_provider(get_settings())


EmbeddingProviderDep = Annotated[EmbeddingProvider, Depends(get_embedding_provider)]


@lru_cache(maxsize=1)
def get_reranker_provider() -> CrossEncoderProvider:
    """Process-wide cross-encoder provider for reranking (Phase 6).

    Cached so bge-reranker-v2-m3's weights load once, not per request.
    Constructing the provider is cheap (weights load lazily on first score, or
    eagerly via `warmup`). Reranking in the API process therefore requires the
    `[embedding]` extra installed (ADR-008); it is overridden with a fake in
    tests. The factory import is local so importing this module never drags in
    the ML stack.
    """
    from app.reranking.factory import create_reranker_provider

    return create_reranker_provider(get_settings())


RerankerProviderDep = Annotated[CrossEncoderProvider, Depends(get_reranker_provider)]


@lru_cache(maxsize=1)
def get_llm_provider() -> LLMProvider | None:
    """Process-wide LLM provider for grounded generation (Phase 8).

    Returns None when generation is disabled or unconfigured, so the chat API can
    surface a clean 503 (distinct from the "no evidence" refusal). Cached so the
    HTTP client is built once. The factory import is local so importing this
    module never pulls in the generation extra; overridden with a fake in tests.
    """
    settings = get_settings()
    if not settings.generation.enabled:
        return None
    from app.generation.errors import GenerationDisabledError
    from app.generation.factory import create_llm_provider

    try:
        return create_llm_provider(settings)
    except GenerationDisabledError:
        return None


LLMProviderDep = Annotated[LLMProvider | None, Depends(get_llm_provider)]
