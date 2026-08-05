"""API tests for the audit-log endpoint (admin-only, read-only)."""

from __future__ import annotations

import uuid

import pytest

from tests.conftest import auth_headers

pytestmark = pytest.mark.asyncio


async def test_audit_log_admin_only(api_client, viewer_user) -> None:
    resp = await api_client.get("/api/v1/audit-log", headers=auth_headers(viewer_user))
    assert resp.status_code == 403


async def test_audit_log_lists_entries(api_client, admin_user) -> None:
    # Creating a document produces an audit entry.
    await api_client.post(
        "/api/v1/documents",
        json={
            "title": "Fee Structure",
            "source_type": "fee_schedule",
            "priority_tier": 4,
            "institution_id": str(uuid.uuid4()),
            "language": "en",
        },
        headers=auth_headers(admin_user),
    )
    resp = await api_client.get("/api/v1/audit-log", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 1
    assert items[0]["action"] == "document_created"
    assert items[0]["metadata"]["target_type"] == "document"
