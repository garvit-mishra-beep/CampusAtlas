"""API tests for the chunk-inspection endpoint (corpus review before Phase 4)."""

from __future__ import annotations

import uuid

import pytest
from app.core.config import get_settings
from app.repositories.document_structure import DocumentStructureRepository
from app.services.chunk_document_service import ChunkDocumentService

from tests.chunking_fixtures import regulation_document
from tests.conftest import auth_headers
from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


async def _seed_corpus(session_factory, admin_user):
    async with session_factory() as session:
        doc = await make_document(session, actor_id=admin_user.id)
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        await DocumentStructureRepository(session).upsert(
            document_version_id=version.id,
            normalized=regulation_document(),
            parse_duration_ms=1,
            normalize_duration_ms=1,
        )
        await ChunkDocumentService(session, settings=get_settings()).chunk_version(version.id)
        await session.commit()
    return version


async def test_list_chunks_returns_corpus_in_order(api_client, session_factory, admin_user) -> None:
    version = await _seed_corpus(session_factory, admin_user)
    resp = await api_client.get(
        f"/api/v1/uploads/{version.id}/chunks", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [c["chunk_index"] for c in items] == list(range(len(items)))

    first = items[0]
    assert first["heading_path"] == ["Examination Rules"]
    assert first["section_path"] == "1"
    assert first["content_hash"]

    table = next(c for c in items if c["chunk_type"] == "table")
    assert table["structured_content"]["headers"] == ["Course", "Min%"]


async def test_chunk_pagination_via_after_index(api_client, session_factory, admin_user) -> None:
    version = await _seed_corpus(session_factory, admin_user)
    first = await api_client.get(
        f"/api/v1/uploads/{version.id}/chunks?limit=1", headers=auth_headers(admin_user)
    )
    body = first.json()
    assert len(body["items"]) == 1
    assert body["next_index"] == 0

    second = await api_client.get(
        f"/api/v1/uploads/{version.id}/chunks?limit=1&after_index=0",
        headers=auth_headers(admin_user),
    )
    assert second.json()["items"][0]["chunk_index"] == 1


async def test_chunks_empty_before_ingestion(api_client, session_factory, admin_user) -> None:
    async with session_factory() as session:
        doc = await make_document(session, actor_id=admin_user.id)
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        await session.commit()

    resp = await api_client.get(
        f"/api/v1/uploads/{version.id}/chunks", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "next_index": None}


async def test_chunks_require_admin(api_client, viewer_user) -> None:
    resp = await api_client.get(
        f"/api/v1/uploads/{uuid.uuid4()}/chunks", headers=auth_headers(viewer_user)
    )
    assert resp.status_code == 403
