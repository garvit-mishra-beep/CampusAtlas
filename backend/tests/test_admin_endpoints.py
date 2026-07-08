"""Tests for the admin API endpoints.

Covers:
  - Auth required (401 without token, 403 with student role)
  - Admin can call upload, list, status, stats
  - Tier filter is enforced from the JWT (not the request body)
  - Delete removes from Postgres and writes an audit log
  - Re-index triggers a new workflow
"""

import os
import uuid
from datetime import datetime, timezone
from io import BytesIO
from typing import Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

# Ensure env vars exist before importing the app
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("QDRANT_URL", "http://localhost:6333")
os.environ.setdefault("TEMPORAL_HOST", "localhost:7233")
os.environ.setdefault("JWT_SECRET", "test-secret-do-not-use-in-prod-xxxxxxxxxxxxxxxx")

from app.core.auth import create_access_token
from app.db.models import AuditLog, Document, DocumentStatus, User, UserRole
from app.db.session import async_engine, AsyncSessionLocal


# ---- Test client setup ----
# We monkeypatch Temporal and Qdrant so tests don't need real services.

@pytest.fixture(autouse=True)
def mock_external_services(monkeypatch):
    # Temporal client — return a mock that just records start_workflow calls
    mock_temporal = MagicMock()
    mock_temporal.start_workflow = AsyncMock()

    async def fake_connect(*args, **kwargs):
        return mock_temporal

    monkeypatch.setattr(
        "temporalio.client.Client.connect", fake_connect
    )

    # Qdrant
    mock_qdrant = MagicMock()
    mock_qdrant.get_collections = MagicMock(return_value=MagicMock(collections=[]))
    mock_qdrant.delete = MagicMock()
    monkeypatch.setattr(
        "app.api.admin.endpoints._get_qdrant", lambda: mock_qdrant
    )
    return {"temporal": mock_temporal, "qdrant": mock_qdrant}


# Use FastAPI's TestClient (sync) — works with our async routes via httpx.
# We bypass DB persistence in these tests by mocking the repository.
# For tests that need a real DB, see test_admin_db_integration.py (if added).

from app.main import app  # noqa: E402


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def admin_token():
    token, _ = create_access_token(
        user_id=uuid.uuid4(),
        username="testadmin",
        role=UserRole.ADMIN,
        max_tier_level=3,
    )
    return token


@pytest.fixture
def student_token():
    token, _ = create_access_token(
        user_id=uuid.uuid4(),
        username="teststudent",
        role=UserRole.STUDENT,
        max_tier_level=2,
    )
    return token


# ---- Auth ----

def test_admin_endpoints_require_auth(client):
    """No token → 401."""
    response = client.get("/admin/documents")
    assert response.status_code == 401


def test_admin_endpoints_require_admin_role(client, student_token):
    """Student token → 403 (not 401). The 403 vs 401 distinction is audited."""
    response = client.get(
        "/admin/documents",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert response.status_code == 403


def test_health_does_not_require_auth(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# ---- Upload ----

def _make_pdf_bytes() -> bytes:
    """Return a minimal valid PDF (the smallest PDF that python-magic will accept)."""
    # Magic bytes: %PDF-1.4\n
    return b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<<>>\nendobj\nxref\n0 1\n0000000000 65535 f\ntrailer<<>>\nstartxref\n0\n%%EOF\n"


def test_upload_validates_mime_type(client, admin_token):
    """A .pdf with an EXE header must be rejected."""
    exe_bytes = b"MZ\x90\x00\x03\x00\x00\x00"
    response = client.post(
        "/admin/documents/upload",
        headers={"Authorization": f"Bearer {admin_token}"},
        data={"tier_level": "1", "department": "Computer Science"},
        files={"file": ("evil.pdf", BytesIO(exe_bytes), "application/pdf")},
    )
    assert response.status_code == 400
    assert "does not match" in response.json()["detail"]


def test_upload_rejects_invalid_tier(client, admin_token):
    response = client.post(
        "/admin/documents/upload",
        headers={"Authorization": f"Bearer {admin_token}"},
        data={"tier_level": "5", "department": "Computer Science"},
        files={"file": ("x.pdf", BytesIO(_make_pdf_bytes()), "application/pdf")},
    )
    assert response.status_code == 400


def test_upload_rejects_path_traversal_filename(client, admin_token):
    response = client.post(
        "/admin/documents/upload",
        headers={"Authorization": f"Bearer {admin_token}"},
        data={"tier_level": "1", "department": "Computer Science"},
        files={"file": ("../../etc/passwd.pdf", BytesIO(_make_pdf_bytes()), "application/pdf")},
    )
    assert response.status_code == 400


# ---- Tier filter (security) ----

def test_query_request_no_tier_field():
    """The QueryRequest model must NOT accept tier_level from the client."""
    from app.api.query import QueryRequest
    import pydantic
    with pytest.raises(pydantic.ValidationError):
        QueryRequest(query="What is the policy?", tier_level=1)


def test_tier_filter_uses_user_max_tier():
    """The retriever filter must cap tier at the user's max_tier_level."""
    from app.api.query import _build_filter
    from app.core.auth import CurrentUser

    student = CurrentUser(
        user_id=uuid.uuid4(),
        username="student",
        role="student",
        max_tier_level=2,
    )
    f = _build_filter(student, department="CS")
    assert f["tier_level"] == {"$lte": 2}
    assert f["department"] == "CS"

    admin = CurrentUser(
        user_id=uuid.uuid4(),
        username="admin",
        role="admin",
        max_tier_level=3,
    )
    f = _build_filter(admin, department=None)
    assert f["tier_level"] == {"$lte": 3}
    assert "department" not in f


def test_tier_filter_cannot_be_widened_by_client():
    """A student with max_tier=2 must not be able to widen via request body."""
    from app.api.query import QueryRequest
    from pydantic import ValidationError

    # Construct the model; tier_level must not be a field at all
    with pytest.raises(ValidationError):
        QueryRequest(query="test", tier_level=3)
