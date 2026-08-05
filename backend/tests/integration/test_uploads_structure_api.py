"""API tests for the structure endpoint and processing-status surfacing (§7)."""

from __future__ import annotations

import uuid

import pytest
from app.models.enums import ProcessingStatus
from app.repositories.document_structure import DocumentStructureRepository
from app.services.processing_status_service import ProcessingStatusService

from tests.conftest import auth_headers, make_normalized_document
from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


async def _seed_version(session_factory, admin_user):
    async with session_factory() as session:
        doc = await make_document(session, actor_id=admin_user.id)
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        await session.commit()
    return version


async def test_get_structure_returns_parsed_result(api_client, session_factory, admin_user) -> None:
    version = await _seed_version(session_factory, admin_user)
    async with session_factory() as session:
        await DocumentStructureRepository(session).upsert(
            document_version_id=version.id,
            normalized=make_normalized_document(),
            parse_duration_ms=5,
            normalize_duration_ms=1,
        )
        await session.commit()

    resp = await api_client.get(
        f"/api/v1/uploads/{version.id}/structure", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["table_count"] == 1
    assert body["parser_name"] == "fake"
    # Metadata is returned separately from the body (brief §5).
    assert "document_metadata" in body
    assert "sections" in body["content"]


async def test_get_structure_404_when_not_parsed(api_client, session_factory, admin_user) -> None:
    version = await _seed_version(session_factory, admin_user)
    resp = await api_client.get(
        f"/api/v1/uploads/{version.id}/structure", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 404


async def test_structure_requires_admin(api_client, session_factory, viewer_user) -> None:
    resp = await api_client.get(
        f"/api/v1/uploads/{uuid.uuid4()}/structure", headers=auth_headers(viewer_user)
    )
    assert resp.status_code == 403


async def test_processing_error_surfaces_on_upload_status(
    api_client, session_factory, admin_user
) -> None:
    version = await _seed_version(session_factory, admin_user)
    async with session_factory() as session:
        await ProcessingStatusService(session).mark(
            version.id, ProcessingStatus.FAILED, error="corrupted_document: bad zip"
        )

    resp = await api_client.get(f"/api/v1/uploads/{version.id}", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    body = resp.json()
    assert body["processing_status"] == "failed"
    assert body["processing_error"] == "corrupted_document: bad zip"
