"""API tests for the document-governance endpoints."""

from __future__ import annotations

import uuid

import pytest

from tests.conftest import auth_headers, pdf_upload_file

pytestmark = pytest.mark.asyncio


def _doc_payload(**overrides) -> dict:
    body = {
        "title": "Attendance Policy",
        "source_type": "policy",
        "priority_tier": 2,
        "institution_id": str(uuid.uuid4()),
        "language": "en",
    }
    body.update(overrides)
    return body


async def _create_document(api_client, admin_user) -> str:
    resp = await api_client.post(
        "/api/v1/documents", json=_doc_payload(), headers=auth_headers(admin_user)
    )
    assert resp.status_code == 201
    return resp.json()["id"]


async def _create_version(
    api_client, admin_user, document_id: str, filename: str = "policy.pdf"
) -> str:
    """Creates a new draft version on an existing document via the real
    upload pipeline (multipart), replacing Phase 2's raw-JSON version-create
    endpoint (removed in Phase 3A — see backend README / memory notes). Each
    call uploads distinct file content so repeated calls for the same
    document don't collide on the duplicate-checksum check."""

    resp = await api_client.post(
        f"/api/v1/documents/{document_id}/upload",
        data={"effective_date": "2026-01-01T00:00:00Z"},
        files=pdf_upload_file(filename, unique=str(uuid.uuid4())),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


# --- auth -------------------------------------------------------------------


async def test_create_document_requires_actor_header(api_client) -> None:
    resp = await api_client.post("/api/v1/documents", json=_doc_payload())
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


async def test_create_document_forbidden_for_non_admin(api_client, viewer_user) -> None:
    resp = await api_client.post(
        "/api/v1/documents", json=_doc_payload(), headers=auth_headers(viewer_user)
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


async def test_unknown_actor_rejected(api_client) -> None:
    resp = await api_client.post(
        "/api/v1/documents",
        json=_doc_payload(),
        headers={"X-Actor-Id": str(uuid.uuid4())},
    )
    assert resp.status_code == 401


# --- create / read ----------------------------------------------------------


async def test_create_and_get_document(api_client, admin_user) -> None:
    doc_id = await _create_document(api_client, admin_user)
    resp = await api_client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "Attendance Policy"
    assert body["created_by"] == str(admin_user.id)


async def test_reader_can_list_documents(api_client, admin_user, viewer_user) -> None:
    await _create_document(api_client, admin_user)
    resp = await api_client.get("/api/v1/documents", headers=auth_headers(viewer_user))
    assert resp.status_code == 200
    assert len(resp.json()["items"]) == 1


async def test_get_missing_document_404(api_client, admin_user) -> None:
    resp = await api_client.get(
        f"/api/v1/documents/{uuid.uuid4()}", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


async def test_invalid_payload_returns_400(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/documents",
        json=_doc_payload(priority_tier=99),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "validation_error"


# --- lifecycle via API ------------------------------------------------------


async def test_publish_flow(api_client, admin_user) -> None:
    doc_id = await _create_document(api_client, admin_user)
    ver_id = await _create_version(api_client, admin_user, doc_id)

    resp = await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{ver_id}/publish",
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["lifecycle_status"] == "active"
    assert body["publication_date"] is not None


async def test_publish_second_version_conflicts(api_client, admin_user) -> None:
    doc_id = await _create_document(api_client, admin_user)
    v1 = await _create_version(api_client, admin_user, doc_id)
    v2 = await _create_version(api_client, admin_user, doc_id)
    await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{v1}/publish", headers=auth_headers(admin_user)
    )
    resp = await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{v2}/publish", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"


async def test_replace_flow_supersedes(api_client, admin_user) -> None:
    doc_id = await _create_document(api_client, admin_user)
    v1 = await _create_version(api_client, admin_user, doc_id)
    await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{v1}/publish", headers=auth_headers(admin_user)
    )
    v2 = await _create_version(api_client, admin_user, doc_id)
    resp = await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{v2}/replace", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    assert resp.json()["lifecycle_status"] == "active"

    old = await api_client.get(
        f"/api/v1/documents/{doc_id}/versions/{v1}", headers=auth_headers(admin_user)
    )
    old_body = old.json()
    assert old_body["lifecycle_status"] == "superseded"
    assert old_body["superseded_by"] == v2


async def test_malformed_actor_header_rejected(api_client) -> None:
    resp = await api_client.post(
        "/api/v1/documents", json=_doc_payload(), headers={"X-Actor-Id": "not-a-uuid"}
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


async def test_retire_flow_succeeds(api_client, admin_user) -> None:
    doc_id = await _create_document(api_client, admin_user)
    ver_id = await _create_version(api_client, admin_user, doc_id)
    await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{ver_id}/publish", headers=auth_headers(admin_user)
    )

    resp = await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{ver_id}/retire", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    assert resp.json()["lifecycle_status"] == "retired"


async def test_retire_draft_is_illegal_transition(api_client, admin_user) -> None:
    doc_id = await _create_document(api_client, admin_user)
    ver_id = await _create_version(api_client, admin_user, doc_id)
    resp = await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{ver_id}/retire",
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "illegal_transition"


async def test_list_versions(api_client, admin_user) -> None:
    doc_id = await _create_document(api_client, admin_user)
    await _create_version(api_client, admin_user, doc_id)
    await _create_version(api_client, admin_user, doc_id)
    resp = await api_client.get(
        f"/api/v1/documents/{doc_id}/versions", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    numbers = [v["version_number"] for v in resp.json()]
    assert numbers == [1, 2]
