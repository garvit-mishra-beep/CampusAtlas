"""Evaluation API tests (brief §17, §23) — run / golden / history / report."""

from __future__ import annotations

import uuid

import pytest

from tests.conftest import auth_headers
from tests.retrieval_fixtures import seed_indexed_document

pytestmark = pytest.mark.asyncio

TEXTS = ["Students must maintain 75% attendance in every course."]


async def _seed(session_factory, admin_user):
    async with session_factory() as session:
        doc, _v, chunks = await seed_indexed_document(session, actor_id=admin_user.id, texts=TEXTS)
        await session.commit()
    return doc, chunks


# --- golden -----------------------------------------------------------------


async def test_golden_builds_a_versioned_dataset(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/evaluation/golden",
        json={"size": 40, "seed": 1},
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["case_count"] == 40
    assert len(body["checksum"]) == 64


async def test_golden_is_admin_only(api_client, viewer_user) -> None:
    resp = await api_client.post(
        "/api/v1/evaluation/golden", json={"size": 5}, headers=auth_headers(viewer_user)
    )
    assert resp.status_code == 403


# --- run --------------------------------------------------------------------


async def test_run_context_scope_persists_and_gates(
    api_client, session_factory, admin_user
) -> None:
    doc, chunks = await _seed(session_factory, admin_user)
    resp = await api_client.post(
        "/api/v1/evaluation/run",
        json={
            "institution_id": str(doc.institution_id),
            "scope": "context",
            "build_label": "ci",
            "dataset_size": 3,
            "compare_baseline": False,
        },
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "run_id" in body and "quality_gate" in body
    assert body["report"]["governance_accuracy"] == 1.0


async def test_run_is_admin_only(api_client, viewer_user) -> None:
    resp = await api_client.post(
        "/api/v1/evaluation/run",
        json={"institution_id": str(uuid.uuid4()), "scope": "retrieval"},
        headers=auth_headers(viewer_user),
    )
    assert resp.status_code == 403


# --- history / report -------------------------------------------------------


async def test_history_and_report_roundtrip(api_client, session_factory, admin_user) -> None:
    doc, _chunks = await _seed(session_factory, admin_user)
    run = await api_client.post(
        "/api/v1/evaluation/run",
        json={
            "institution_id": str(doc.institution_id),
            "scope": "retrieval",
            "build_label": "ci",
            "dataset_size": 2,
            "compare_baseline": False,
        },
        headers=auth_headers(admin_user),
    )
    run_id = run.json()["run_id"]

    history = await api_client.get("/api/v1/evaluation/history", headers=auth_headers(admin_user))
    assert history.status_code == 200
    assert any(r["run_id"] == run_id for r in history.json()["runs"])

    report = await api_client.get(
        f"/api/v1/evaluation/report/{run_id}", headers=auth_headers(admin_user)
    )
    assert report.status_code == 200
    assert "content_hash" in report.json()


async def test_report_not_found(api_client, admin_user) -> None:
    resp = await api_client.get(
        f"/api/v1/evaluation/report/{uuid.uuid4()}", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 404
