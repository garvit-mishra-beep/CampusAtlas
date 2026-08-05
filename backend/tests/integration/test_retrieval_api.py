"""Retrieval API tests (brief §12) — search / explain / debug."""

from __future__ import annotations

import uuid

import pytest

from tests.conftest import auth_headers
from tests.retrieval_fixtures import query_for, seed_indexed_document

pytestmark = pytest.mark.asyncio

TEXTS = [
    "Students must maintain 75% attendance in every course.",
    "The revaluation window closes ten days after the result is declared.",
]


@pytest.fixture
def retrieval_client(api_client):
    """The shared api_client already overrides the embedding provider with the
    deterministic fake (see conftest), so retrieval runs without BGE-M3."""
    return api_client


async def _seed(session_factory, admin_user):
    async with session_factory() as session:
        doc, _v, chunks = await seed_indexed_document(session, actor_id=admin_user.id, texts=TEXTS)
        await session.commit()
    return doc, chunks


def _body(institution_id, query, **kw):
    return {"query": query, "institution_id": str(institution_id), **kw}


# --- search -----------------------------------------------------------------


async def test_search_returns_ranked_candidates(
    retrieval_client, session_factory, admin_user
) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await retrieval_client.post(
        "/api/v1/retrieval/search",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["candidate_count"] >= 1
    top = body["candidates"][0]
    assert top["chunk_id"] == str(chunks[0].id)
    assert top["final_rank"] == 1
    assert top["governance"]["active"] is True
    assert top["content"]
    assert "timings" in body and body["timings"]["total_ms"] >= 0


async def test_search_requires_an_actor(retrieval_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await retrieval_client.post(
        "/api/v1/retrieval/search", json=_body(doc.institution_id, "attendance")
    )
    assert resp.status_code == 401


async def test_search_rejects_empty_query(retrieval_client, admin_user) -> None:
    resp = await retrieval_client.post(
        "/api/v1/retrieval/search",
        json=_body(uuid.uuid4(), ""),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 400  # pydantic min_length → validation error


async def test_search_reader_role_allowed(
    retrieval_client, session_factory, admin_user, viewer_user
) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await retrieval_client.post(
        "/api/v1/retrieval/search",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 200


# --- explain ----------------------------------------------------------------


async def test_explain_returns_ranking_provenance(
    retrieval_client, session_factory, admin_user
) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await retrieval_client.post(
        "/api/v1/retrieval/explain",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    exp = resp.json()["explanations"][0]
    assert exp["final_rank"] == 1
    assert "dense" in exp["source_rankings"] and "sparse" in exp["source_rankings"]
    assert exp["governance"]["active"] is True
    assert "content" not in exp  # explain omits the evidence payload


async def test_explain_is_admin_only(retrieval_client, session_factory, viewer_user) -> None:
    resp = await retrieval_client.post(
        "/api/v1/retrieval/explain",
        json=_body(uuid.uuid4(), "attendance"),
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 403


# --- debug ------------------------------------------------------------------


async def test_debug_exposes_the_full_pipeline(
    retrieval_client, session_factory, admin_user
) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await retrieval_client.post(
        "/api/v1/retrieval/debug",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["dense_leg"]  # raw per-leg hits
    assert "sparse_leg" in body
    assert "dropped" in body
    assert body["candidates"]
    assert body["timings"]["dense_ms"] >= 0


async def test_debug_is_admin_only(retrieval_client, viewer_user) -> None:
    resp = await retrieval_client.post(
        "/api/v1/retrieval/debug",
        json=_body(uuid.uuid4(), "attendance"),
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 403
