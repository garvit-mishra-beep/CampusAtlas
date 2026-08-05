"""Grounded-generation API tests (brief §14) — chat / stream / debug / explain."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio

from tests.conftest import auth_headers
from tests.retrieval_fixtures import query_for, seed_indexed_document

pytestmark = pytest.mark.asyncio

TEXTS = [
    "Students must maintain 75% attendance in every course.",
    "The revaluation window closes ten days after the result is declared.",
]


async def _seed(session_factory, admin_user):
    async with session_factory() as session:
        doc, _v, chunks = await seed_indexed_document(session, actor_id=admin_user.id, texts=TEXTS)
        await session.commit()
    return doc, chunks


def _body(institution_id, query, **kw):
    return {"query": query, "institution_id": str(institution_id), **kw}


@pytest_asyncio.fixture
async def chat_disabled_client(
    engine, session_factory, fake_storage, fake_arq
) -> AsyncIterator[object]:
    """An API client where the LLM provider is None (generation disabled)."""
    from app.core.arq import get_arq_pool
    from app.core.config import get_settings
    from app.core.dependencies import (
        get_embedding_provider,
        get_llm_provider,
        get_reranker_provider,
    )
    from app.core.storage import get_storage_client
    from app.db.session import get_session
    from app.main import create_app
    from httpx import ASGITransport, AsyncClient

    from tests.embedding_fixtures import FakeEmbeddingProvider
    from tests.reranking_fixtures import FakeCrossEncoderProvider

    get_settings.cache_clear()
    app = create_app()

    async def _override_get_session() -> AsyncIterator[object]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_session] = _override_get_session
    app.dependency_overrides[get_storage_client] = lambda: fake_storage
    app.dependency_overrides[get_arq_pool] = lambda: fake_arq
    app.dependency_overrides[get_embedding_provider] = lambda: FakeEmbeddingProvider()
    app.dependency_overrides[get_reranker_provider] = lambda: FakeCrossEncoderProvider()
    app.dependency_overrides[get_llm_provider] = lambda: None  # generation disabled

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


# --- chat -------------------------------------------------------------------


async def test_chat_returns_grounded_answer(api_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/chat",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["refused"] is False
    assert body["answer"]
    assert body["citations"]
    assert body["grounding_score"] > 0
    assert body["provider"] == "fake"


async def test_chat_requires_an_actor(api_client, session_factory, admin_user) -> None:
    doc, _chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post("/api/v1/chat", json=_body(doc.institution_id, "hi"))
    assert resp.status_code == 401


async def test_chat_rejects_empty_query(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/chat", json=_body(uuid.uuid4(), ""), headers=auth_headers(admin_user)
    )
    assert resp.status_code == 400


async def test_chat_disabled_returns_503(chat_disabled_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await chat_disabled_client.post(
        "/api/v1/chat",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "generation_unavailable"


# --- stream -----------------------------------------------------------------


async def test_chat_stream_returns_grounded_text(api_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/chat/stream",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    assert "attendance" in resp.text.lower()


# --- debug / explain --------------------------------------------------------


async def test_debug_exposes_grounding(api_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/chat/debug",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["grounding"] is not None
    assert body["validation"] is not None
    assert body["context_block_count"] >= 1


async def test_debug_is_admin_only(api_client, viewer_user) -> None:
    resp = await api_client.post(
        "/api/v1/chat/debug",
        json=_body(uuid.uuid4(), "attendance"),
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 403


async def test_explain_returns_grounding_and_validation(
    api_client, session_factory, admin_user
) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/chat/explain",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "grounding" in body and "validation" in body
    assert "answer" not in body  # explain omits the answer text


async def test_explain_is_admin_only(api_client, viewer_user) -> None:
    resp = await api_client.post(
        "/api/v1/chat/explain",
        json=_body(uuid.uuid4(), "attendance"),
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 403
