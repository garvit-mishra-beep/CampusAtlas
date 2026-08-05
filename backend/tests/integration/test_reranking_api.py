"""Reranking API tests (brief §13) — rerank / explain / debug."""

from __future__ import annotations

import os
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


@pytest_asyncio.fixture
async def reranking_client(
    engine, session_factory, fake_storage, fake_arq
) -> AsyncIterator[object]:
    """An API client with RERANKING_ENABLED=true. Mirrors `api_client` but flips
    the reranking flag on this app instance, and restores the env afterwards."""
    from app.core.arq import get_arq_pool
    from app.core.config import get_settings
    from app.core.dependencies import get_embedding_provider, get_reranker_provider
    from app.core.storage import get_storage_client
    from app.db.session import get_session
    from app.main import create_app
    from httpx import ASGITransport, AsyncClient

    from tests.embedding_fixtures import FakeEmbeddingProvider
    from tests.reranking_fixtures import FakeCrossEncoderProvider

    previous = os.environ.get("RERANKING_ENABLED")
    os.environ["RERANKING_ENABLED"] = "true"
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

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
    if previous is None:
        os.environ.pop("RERANKING_ENABLED", None)
    else:
        os.environ["RERANKING_ENABLED"] = previous
    get_settings.cache_clear()


async def _seed(session_factory, admin_user):
    async with session_factory() as session:
        doc, _v, chunks = await seed_indexed_document(session, actor_id=admin_user.id, texts=TEXTS)
        await session.commit()
    return doc, chunks


def _body(institution_id, query, **kw):
    return {"query": query, "institution_id": str(institution_id), **kw}


# --- rerank ------------------------------------------------------------------


async def test_rerank_returns_reranked_candidates(
    reranking_client, session_factory, admin_user
) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await reranking_client.post(
        "/api/v1/reranking/rerank",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["reranked"] is True
    assert body["fallback_reason"] is None
    assert body["candidate_count"] >= 1
    top = body["candidates"][0]
    assert top["chunk_id"] == str(chunks[0].id)
    assert top["final_rank"] == 1
    assert 0.0 <= top["cross_encoder_score"] <= 1.0
    assert top["governance"]["active"] is True
    assert top["content"]


async def test_rerank_requires_an_actor(api_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/reranking/rerank", json=_body(doc.institution_id, "attendance")
    )
    assert resp.status_code == 401


async def test_rerank_disabled_falls_back(api_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/reranking/rerank",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["reranked"] is False
    assert body["fallback_reason"] == "reranking_disabled"
    assert body["candidate_count"] >= 1  # hybrid ordering still served


async def test_rerank_rejects_empty_query(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/reranking/rerank",
        json=_body(uuid.uuid4(), ""),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 400


# --- explain -----------------------------------------------------------------


async def test_explain_returns_rank_provenance(
    reranking_client, session_factory, admin_user
) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await reranking_client.post(
        "/api/v1/reranking/explain",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    exp = resp.json()["explanations"][0]
    assert exp["final_rank"] == 1
    assert "cross_encoder_score" in exp
    assert "original_rank" in exp and "rank_change" in exp
    assert exp["governance"]["active"] is True
    assert "content" not in exp  # explain omits the evidence payload


async def test_explain_is_admin_only(api_client, viewer_user) -> None:
    resp = await api_client.post(
        "/api/v1/reranking/explain",
        json=_body(uuid.uuid4(), "attendance"),
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 403


# --- debug -------------------------------------------------------------------


async def test_debug_exposes_orderings(reranking_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await reranking_client.post(
        "/api/v1/reranking/debug",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["reranked"] is True
    assert body["original_ordering"]
    assert body["reranked_ordering"]
    assert "promotions" in body and "demotions" in body
    assert body["candidates"]


async def test_debug_is_admin_only(api_client, viewer_user) -> None:
    resp = await api_client.post(
        "/api/v1/reranking/debug",
        json=_body(uuid.uuid4(), "attendance"),
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 403
