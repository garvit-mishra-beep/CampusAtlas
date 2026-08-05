"""Integration tests for Phase 12 Extensions (Jobs, Multi-tenancy, Feature Flags, Model Rollback, Config snapshots)."""

from __future__ import annotations

import uuid
import pytest

from tests.conftest import auth_headers
from tests.integration.helpers import make_document
from app.models.admin import BackgroundJob, FeatureFlag, ModelConfiguration, PromptVersion
from app.admin.repository import AdminRepository

pytestmark = pytest.mark.asyncio


async def test_jobs_management_endpoints(api_client, admin_user) -> None:
    # 1. Create a background job
    payload = {"type": "reindex", "params": {"document_id": str(uuid.uuid4())}}
    resp = await api_client.post(
        "/api/v1/admin/jobs", json=payload, headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "id" in body
    assert body["type"] == "reindex"
    assert body["status"] == "queued"

    job_id = body["id"]

    # 2. Get the created job
    resp = await api_client.get(f"/api/v1/admin/jobs/{job_id}", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    assert resp.json()["id"] == job_id
    assert resp.json()["status"] == "queued"

    # 3. List background jobs
    resp = await api_client.get("/api/v1/admin/jobs", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    assert len(resp.json()["jobs"]) >= 1

    # 4. Cancel the job
    resp = await api_client.post(
        f"/api/v1/admin/jobs/{job_id}/cancel", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"

    # 5. Retry the cancelled job
    resp = await api_client.post(
        f"/api/v1/admin/jobs/{job_id}/retry", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    new_job_id = resp.json()["id"]
    assert new_job_id != job_id
    assert resp.json()["status"] == "queued"


async def test_feature_flags_toggling_and_seeding(api_client, admin_user) -> None:
    # 1. List flags to trigger default seeding
    resp = await api_client.get("/api/v1/admin/features", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    features = resp.json()["features"]
    assert len(features) == 7
    flag_names = {f["name"] for f in features}
    assert "hybrid_retrieval" in flag_names
    assert "cross_encoder" in flag_names

    # All should be enabled by default
    for f in features:
        assert f["enabled"] is True

    # 2. Toggle hybrid_retrieval flag to false
    resp = await api_client.post(
        "/api/v1/admin/features",
        json={"name": "hybrid_retrieval", "enabled": False},
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    assert resp.json()["enabled"] is False

    # Check that is_enabled retrieves correct state
    resp = await api_client.get("/api/v1/admin/features", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    hybrid_flag = [f for f in resp.json()["features"] if f["name"] == "hybrid_retrieval"][0]
    assert hybrid_flag["enabled"] is False


async def test_model_switching_rollback_and_validation(api_client, admin_user) -> None:
    # 1. Successful change configuration
    payload = {
        "dense_model": "bge-m3-v2",
        "sparse_model": "bge-m3-sparse-v2",
        "generation_model": "gemini-1.5-pro",
    }
    resp = await api_client.post(
        "/api/v1/admin/models/change", json=payload, headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    assert resp.json()["dense_model"] == "bge-m3-v2"
    assert resp.json()["active"] is True
    assert resp.json()["version"] == 1

    # 2. Rejected validation change
    payload = {
        "dense_model": "bge-m3-v3",
        "sparse_model": "bge-m3-sparse-v3",
        "generation_model": "fail-validation",
    }
    resp = await api_client.post(
        "/api/v1/admin/models/change", json=payload, headers=auth_headers(admin_user)
    )
    assert resp.status_code == 400
    assert "validation failed" in resp.json()["error"]["message"]

    # 3. Create second model config for rollback check
    payload = {
        "dense_model": "bge-m3-v4",
        "sparse_model": "bge-m3-sparse-v4",
        "generation_model": "gemini-1.5-flash",
    }
    resp = await api_client.post(
        "/api/v1/admin/models/change", json=payload, headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    assert resp.json()["version"] == 2

    # Verify models route serves the active DB config
    resp = await api_client.get("/api/v1/admin/models", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    assert resp.json()["embedding"]["model"] == "bge-m3-v4"

    # 4. Rollback to version 1
    resp = await api_client.post("/api/v1/admin/models/rollback", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    assert resp.json()["version"] == 1
    assert resp.json()["dense_model"] == "bge-m3-v2"


async def test_configuration_snapshots(api_client, admin_user) -> None:
    # 1. Export snapshot
    resp = await api_client.get("/api/v1/admin/config/export", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    snapshot = resp.json()
    assert "feature_flags" in snapshot
    assert "prompts" in snapshot

    # 2. Import snapshot
    resp = await api_client.post(
        "/api/v1/admin/config/import", json={"data": snapshot}, headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    assert resp.json()["imported"] is True


async def test_multi_tenant_isolation(api_client, session_factory, admin_user) -> None:
    from app.models.user import User
    from app.models.enums import UserRole

    # Create a second admin user belonging to a different tenant
    tenant_b_id = uuid.uuid4()
    async with session_factory() as session:
        user_b = User(
            id=uuid.uuid4(),
            email="admin_b@uni.edu",
            full_name="Admin B",
            role=UserRole.ADMIN,
            is_active=True,
            institution_id=tenant_b_id,
        )
        session.add(user_b)
        await session.commit()

    # 1. Create a job for Tenant A (admin_user)
    payload = {"type": "reindex", "params": {}}
    resp = await api_client.post(
        "/api/v1/admin/jobs", json=payload, headers=auth_headers(admin_user)
    )
    job_id = resp.json()["id"]

    # 2. Try to get or cancel that job using Tenant B credentials
    resp = await api_client.get(f"/api/v1/admin/jobs/{job_id}", headers=auth_headers(user_b))
    # It should not find it (either filters out or 404s since it checks Tenant B's boundary)
    assert resp.status_code == 404

    # 3. Create a feature flag override on Tenant A
    await api_client.post(
        "/api/v1/admin/features",
        json={"name": "cross_encoder", "enabled": False},
        headers=auth_headers(admin_user),
    )

    # 4. Verify Tenant B's feature flags are unaffected and still active
    resp = await api_client.get("/api/v1/admin/features", headers=auth_headers(user_b))
    b_flags = resp.json()["features"]
    b_cross_encoder = [f for f in b_flags if f["name"] == "cross_encoder"][0]
    assert b_cross_encoder["enabled"] is True
