"""API tests for the upload pipeline (`POST /documents/upload`,
`POST /documents/{id}/upload`, `/uploads`) — brief §15."""

from __future__ import annotations

import uuid

import pytest

from tests.conftest import (
    auth_headers,
    fake_docx_bytes,
    fake_pdf_bytes,
    pdf_upload_file,
)

pytestmark = pytest.mark.asyncio

PDF_MIME = "application/pdf"


def _doc_form(**overrides) -> dict:
    body = {
        "title": "Attendance Policy",
        "source_type": "policy",
        "priority_tier": "2",
        "institution_id": str(uuid.uuid4()),
        "language": "en",
        "effective_date": "2026-01-01T00:00:00Z",
    }
    body.update(overrides)
    return body


# --- POST /documents/upload -----------------------------------------------------


async def test_upload_new_document_success(api_client, admin_user, fake_arq) -> None:
    resp = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files=pdf_upload_file(unique="1"),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["lifecycle_status"] == "draft"
    assert body["processing_status"] == "queued"
    assert body["version_number"] == 1
    assert body["original_filename"] == "policy.pdf"
    assert "file_path" not in body  # never expose the internal storage key
    assert len(fake_arq.enqueued) == 1


async def test_upload_requires_admin(api_client, viewer_user) -> None:
    resp = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files=pdf_upload_file(unique="2"),
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 403


async def test_upload_requires_actor_header(api_client) -> None:
    resp = await api_client.post(
        "/api/v1/documents/upload", data=_doc_form(), files=pdf_upload_file(unique="3")
    )
    assert resp.status_code == 401


async def test_upload_wrong_mime_declared_rejected(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files={"file": ("policy.pdf", fake_pdf_bytes(unique="4"), "text/plain")},
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "unsupported_file_type"


async def test_upload_unsupported_extension_rejected(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files={"file": ("virus.exe", b"MZ" + b"0" * 2000, "application/octet-stream")},
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 400


async def test_upload_content_mismatch_rejected(api_client, admin_user) -> None:
    """Real content is an EXE, dressed up with a .pdf name and matching
    declared Content-Type — only magic-byte sniffing catches this."""
    exe_bytes = b"MZ" + b"\x00" * 2000
    resp = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files={"file": ("policy.pdf", exe_bytes, PDF_MIME)},
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "unsupported_file_type"


async def test_upload_empty_file_rejected(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files={"file": ("policy.pdf", b"", PDF_MIME)},
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "empty_file"


async def test_upload_undersized_file_rejected(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files={"file": ("policy.pdf", b"%PDF-1.4\n%%EOF", PDF_MIME)},
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "file_too_small"


async def test_upload_oversized_file_rejected(api_client, admin_user, monkeypatch) -> None:
    from app.core import config

    config.get_settings.cache_clear()
    monkeypatch.setenv("MAX_UPLOAD_SIZE_BYTES", "500")
    config.get_settings.cache_clear()
    try:
        resp = await api_client.post(
            "/api/v1/documents/upload",
            data=_doc_form(),
            files=pdf_upload_file(unique="oversized-check"),
            headers=auth_headers(admin_user),
        )
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "file_too_large"
    finally:
        config.get_settings.cache_clear()


async def test_upload_docx_success(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(title="Registration Circular"),
        files={
            "file": (
                "circular.docx",
                fake_docx_bytes(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 201, resp.text


async def test_duplicate_checksum_returns_409(api_client, admin_user) -> None:
    files = pdf_upload_file(unique="dup-check")
    first = await api_client.post(
        "/api/v1/documents/upload", data=_doc_form(), files=files, headers=auth_headers(admin_user)
    )
    assert first.status_code == 201

    second = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(title="A different title"),
        files=pdf_upload_file(unique="dup-check"),
        headers=auth_headers(admin_user),
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "duplicate_document"


# --- POST /documents/{id}/upload ------------------------------------------------


async def test_upload_new_version_on_existing_document(api_client, admin_user) -> None:
    create = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files=pdf_upload_file(unique="base"),
        headers=auth_headers(admin_user),
    )
    document_id = create.json()["document_id"]

    resp = await api_client.post(
        f"/api/v1/documents/{document_id}/upload",
        data={"effective_date": "2026-02-01T00:00:00Z"},
        files=pdf_upload_file(unique="second-version"),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["version_number"] == 2
    assert resp.json()["document_id"] == document_id


async def test_upload_new_version_missing_document_404(api_client, admin_user) -> None:
    resp = await api_client.post(
        f"/api/v1/documents/{uuid.uuid4()}/upload",
        data={"effective_date": "2026-02-01T00:00:00Z"},
        files=pdf_upload_file(unique="orphan"),
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 404


# --- /uploads ------------------------------------------------------------------


async def test_list_uploads(api_client, admin_user) -> None:
    await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files=pdf_upload_file(unique="list-1"),
        headers=auth_headers(admin_user),
    )
    await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(title="Another Doc"),
        files=pdf_upload_file(unique="list-2"),
        headers=auth_headers(admin_user),
    )

    resp = await api_client.get("/api/v1/uploads", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    assert len(resp.json()["items"]) == 2


async def test_list_uploads_requires_admin(api_client, viewer_user) -> None:
    resp = await api_client.get("/api/v1/uploads", headers=auth_headers(viewer_user))
    assert resp.status_code == 403


async def test_get_upload_status(api_client, admin_user) -> None:
    create = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files=pdf_upload_file(unique="status-check"),
        headers=auth_headers(admin_user),
    )
    upload_id = create.json()["id"]

    resp = await api_client.get(f"/api/v1/uploads/{upload_id}", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    assert resp.json()["processing_status"] == "queued"


async def test_get_missing_upload_404(api_client, admin_user) -> None:
    resp = await api_client.get(f"/api/v1/uploads/{uuid.uuid4()}", headers=auth_headers(admin_user))
    assert resp.status_code == 404


async def test_delete_missing_upload_404(api_client, admin_user) -> None:
    resp = await api_client.delete(
        f"/api/v1/uploads/{uuid.uuid4()}", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 404


async def test_delete_draft_upload(api_client, admin_user, fake_storage) -> None:
    create = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files=pdf_upload_file(unique="delete-me"),
        headers=auth_headers(admin_user),
    )
    upload_id = create.json()["id"]
    assert len(fake_storage.objects) == 1

    resp = await api_client.delete(f"/api/v1/uploads/{upload_id}", headers=auth_headers(admin_user))
    assert resp.status_code == 204
    assert fake_storage.objects == {}

    follow_up = await api_client.get(
        f"/api/v1/uploads/{upload_id}", headers=auth_headers(admin_user)
    )
    assert follow_up.status_code == 404


async def test_delete_published_upload_rejected(api_client, admin_user) -> None:
    create = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files=pdf_upload_file(unique="publish-then-delete"),
        headers=auth_headers(admin_user),
    )
    body = create.json()
    await api_client.post(
        f"/api/v1/documents/{body['document_id']}/versions/{body['version_id']}/publish",
        headers=auth_headers(admin_user),
    )

    resp = await api_client.delete(
        f"/api/v1/uploads/{body['id']}", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 409


async def test_delete_upload_requires_admin(api_client, admin_user, viewer_user) -> None:
    create = await api_client.post(
        "/api/v1/documents/upload",
        data=_doc_form(),
        files=pdf_upload_file(unique="viewer-delete-attempt"),
        headers=auth_headers(admin_user),
    )
    upload_id = create.json()["id"]

    resp = await api_client.delete(
        f"/api/v1/uploads/{upload_id}", headers=auth_headers(viewer_user)
    )
    assert resp.status_code == 403
