"""Context Assembly API tests (brief §17) — build / explain / debug."""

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


async def _seed(session_factory, admin_user):
    async with session_factory() as session:
        doc, _v, chunks = await seed_indexed_document(session, actor_id=admin_user.id, texts=TEXTS)
        await session.commit()
    return doc, chunks


def _body(institution_id, query, **kw):
    return {"query": query, "institution_id": str(institution_id), **kw}


# --- build ------------------------------------------------------------------


async def test_build_returns_a_context_package(api_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/context/build",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["sufficient"] is True
    assert body["block_count"] >= 1
    assert body["citation_coverage"] == 1.0
    top = body["blocks"][0]
    assert top["chunk_id"] == str(chunks[0].id)
    assert top["text"]
    assert top["citations"][0]["document_id"] == str(doc.id)


async def test_build_requires_an_actor(api_client, session_factory, admin_user) -> None:
    doc, _chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post("/api/v1/context/build", json=_body(doc.institution_id, "hi"))
    assert resp.status_code == 401


async def test_build_rejects_empty_query(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/context/build",
        json=_body(uuid.uuid4(), ""),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 400


async def test_build_custom_budget_and_ordering(api_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/context/build",
        json=_body(
            doc.institution_id,
            query_for(chunks[0]),
            token_budget=2000,
            ordering_strategy="document",
        ),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    assert resp.json()["token_budget"] == 2000


# --- explain ----------------------------------------------------------------


async def test_explain_omits_evidence_text(api_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/context/explain",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["blocks"][0]["text"] is None  # provenance only
    assert "trace" in body and body["trace"]


async def test_explain_is_admin_only(api_client, viewer_user) -> None:
    resp = await api_client.post(
        "/api/v1/context/explain",
        json=_body(uuid.uuid4(), "attendance"),
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 403


# --- debug ------------------------------------------------------------------


async def test_debug_exposes_orderings_and_trace(api_client, session_factory, admin_user) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/context/debug",
        json=_body(doc.institution_id, query_for(chunks[0])),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["reranked_evidence"]
    assert body["assembled_order"]
    assert "trace" in body
    assert body["blocks"]


async def test_debug_is_admin_only(api_client, viewer_user) -> None:
    resp = await api_client.post(
        "/api/v1/context/debug",
        json=_body(uuid.uuid4(), "attendance"),
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 403
