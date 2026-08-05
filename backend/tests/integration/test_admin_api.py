"""Operations & Administration API (brief §15, §16) — RBAC, audit, versioning."""

from __future__ import annotations

import pytest

from tests.conftest import auth_headers
from tests.integration.helpers import make_document, make_version
from tests.retrieval_fixtures import seed_indexed_document

pytestmark = pytest.mark.asyncio

TEXTS = ["Students must maintain 75% attendance in every course."]


async def _seed_published(session_factory, admin_user):
    async with session_factory() as session:
        doc, _v, chunks = await seed_indexed_document(
            session,
            actor_id=admin_user.id,
            texts=TEXTS,
            institution_id=admin_user.institution_id,
        )
        await session.commit()
    return doc, chunks


# --- RBAC (brief §16) -------------------------------------------------------


async def test_admin_endpoints_reject_non_admin(api_client, viewer_user) -> None:
    for path in (
        "/api/v1/admin/corpus/analytics",
        "/api/v1/admin/models",
        "/api/v1/admin/system/status",
        "/api/v1/admin/audit",
    ):
        resp = await api_client.get(path, headers=auth_headers(viewer_user))
        assert resp.status_code == 403


async def test_admin_endpoints_require_an_actor(api_client) -> None:
    assert (await api_client.get("/api/v1/admin/audit")).status_code == 401


# --- corpus / analytics -----------------------------------------------------


async def test_corpus_analytics(api_client, session_factory, admin_user) -> None:
    await _seed_published(session_factory, admin_user)
    resp = await api_client.get("/api/v1/admin/corpus/analytics", headers=auth_headers(admin_user))
    assert resp.status_code == 200
    body = resp.json()
    assert body["documents"] >= 1 and body["chunks"] >= 1
    assert "embedding_coverage" in body and "versions_by_status" in body


async def test_reindex_enqueues_and_audits(api_client, session_factory, admin_user) -> None:
    doc, _chunks = await _seed_published(session_factory, admin_user)
    resp = await api_client.post(
        f"/api/v1/admin/corpus/documents/{doc.id}/reindex", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    assert resp.json()["queued"] is True
    audit = await api_client.get(
        "/api/v1/admin/audit?resource=corpus", headers=auth_headers(admin_user)
    )
    assert any(a["action"] == "reindex" for a in audit.json()["actions"])


# --- governance (never bypassed) --------------------------------------------


async def test_governance_publish_via_admin(api_client, session_factory, admin_user) -> None:
    async with session_factory() as session:
        doc = await make_document(session, actor_id=admin_user.id)
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        await session.commit()
        doc_id, version_id = doc.id, version.id

    resp = await api_client.post(
        f"/api/v1/admin/governance/documents/{doc_id}/versions/{version_id}/publish",
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "active"

    lineage = await api_client.get(
        f"/api/v1/admin/corpus/documents/{doc_id}/versions", headers=auth_headers(admin_user)
    )
    assert lineage.json()["versions"][0]["status"] == "active"


# --- prompt management (versioned, immutable) -------------------------------


async def test_prompt_versioning_and_single_active(api_client, admin_user) -> None:
    h = auth_headers(admin_user)
    v1 = await api_client.post(
        "/api/v1/admin/prompts",
        json={"name": "answer", "template": "Answer only from the evidence provided."},
        headers=h,
    )
    assert v1.status_code == 200
    v1_id = v1.json()["id"]
    v2 = await api_client.post(
        "/api/v1/admin/prompts",
        json={"name": "answer", "template": "Answer strictly from the supplied evidence blocks."},
        headers=h,
    )
    v2_id = v2.json()["id"]

    await api_client.post(f"/api/v1/admin/prompts/{v1_id}/activate", headers=h)
    await api_client.post(f"/api/v1/admin/prompts/{v2_id}/activate", headers=h)

    listing = (await api_client.get("/api/v1/admin/prompts?name=answer", headers=h)).json()[
        "prompts"
    ]
    active = [p for p in listing if p["active"]]
    assert len(active) == 1 and active[0]["id"] == v2_id  # only one active

    # rollback re-activates v1 (immutably)
    await api_client.post(f"/api/v1/admin/prompts/{v1_id}/rollback", headers=h)
    listing = (await api_client.get("/api/v1/admin/prompts?name=answer", headers=h)).json()[
        "prompts"
    ]
    assert [p for p in listing if p["active"]][0]["id"] == v1_id


async def test_prompt_validation_rejects_short(api_client, admin_user) -> None:
    resp = await api_client.post(
        "/api/v1/admin/prompts",
        json={"name": "x", "template": "too short"},
        headers=auth_headers(admin_user),
    )
    assert resp.status_code == 400


# --- dictionary (versioned import/export) -----------------------------------


async def test_dictionary_import_export(api_client, admin_user) -> None:
    h = auth_headers(admin_user)
    created = await api_client.post(
        "/api/v1/admin/dictionary",
        json={"kind": "synonyms", "entries": {"attendance": ["presence"]}, "activate": True},
        headers=h,
    )
    assert created.status_code == 200
    export = await api_client.get("/api/v1/admin/dictionary/synonyms/export", headers=h)
    assert export.json()["entries"] == {"attendance": ["presence"]}


# --- feedback ---------------------------------------------------------------


async def test_feedback_submit_and_review(api_client, admin_user, viewer_user) -> None:
    submitted = await api_client.post(
        "/api/v1/admin/feedback",
        json={"feedback_type": "not_helpful", "question": "attendance?", "comment": "incomplete"},
        headers=auth_headers(viewer_user),  # any actor may submit feedback
    )
    assert submitted.status_code == 200
    review = await api_client.get("/api/v1/admin/feedback", headers=auth_headers(admin_user))
    assert any(f["type"] == "not_helpful" for f in review.json()["feedback"])
    summary = await api_client.get(
        "/api/v1/admin/feedback/summary", headers=auth_headers(admin_user)
    )
    assert summary.json().get("not_helpful", 0) >= 1


# --- scheduling -------------------------------------------------------------


async def test_scheduling_crud(api_client, admin_user) -> None:
    h = auth_headers(admin_user)
    created = await api_client.post(
        "/api/v1/admin/system/schedules",
        json={"name": "nightly-eval", "operation": "evaluation", "cron": "0 2 * * *"},
        headers=h,
    )
    assert created.status_code == 200
    task_id = created.json()["id"]
    listing = await api_client.get("/api/v1/admin/system/schedules", headers=h)
    assert any(t["id"] == task_id for t in listing.json()["schedules"])
    deleted = await api_client.delete(f"/api/v1/admin/system/schedules/{task_id}", headers=h)
    assert deleted.json()["deleted"] is True


# --- models / system / audit / evaluation -----------------------------------


async def test_models_and_system_status(api_client, admin_user) -> None:
    h = auth_headers(admin_user)
    models = await api_client.get("/api/v1/admin/models", headers=h)
    assert models.status_code == 200 and "generation" in models.json()
    status = await api_client.get("/api/v1/admin/system/status", headers=h)
    assert status.status_code == 200
    assert "components" in status.json() and "alerts" in status.json()


async def test_evaluation_history_reads(api_client, admin_user) -> None:
    resp = await api_client.get(
        "/api/v1/admin/evaluation/history", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200
    assert "runs" in resp.json()


async def test_admin_action_is_audited(api_client, admin_user) -> None:
    h = auth_headers(admin_user)
    await api_client.post(
        "/api/v1/admin/prompts",
        json={"name": "audited", "template": "Answer from the evidence only, please."},
        headers=h,
    )
    audit = await api_client.get("/api/v1/admin/audit?resource=prompt", headers=h)
    assert any(
        a["action"] == "create" and a["resource"] == "prompt" for a in audit.json()["actions"]
    )


async def test_admin_edge_cases_and_coverage(api_client, admin_user) -> None:
    import uuid

    h = auth_headers(admin_user)

    # 1. Compare prompts (covers compare method, routes)
    p1 = await api_client.post(
        "/api/v1/admin/prompts",
        json={"name": "comp", "template": "This is template one template one template one"},
        headers=h,
    )
    p2 = await api_client.post(
        "/api/v1/admin/prompts",
        json={"name": "comp", "template": "This is template two template two template two"},
        headers=h,
    )
    p1_id = p1.json()["id"]
    p2_id = p2.json()["id"]

    cmp = await api_client.get(f"/api/v1/admin/prompts/compare?a={p1_id}&b={p2_id}", headers=h)
    assert cmp.status_code == 200
    assert cmp.json()["identical"] is False

    # 2. Prompt validation too long (covers validate template too long error block)
    long_template = "x" * 20001
    bad_p = await api_client.post(
        "/api/v1/admin/prompts",
        json={"name": "long", "template": long_template},
        headers=h,
    )
    assert bad_p.status_code == 400
    assert "template too long" in bad_p.json()["error"]["message"]

    # 3. Prompt version not found (covers Prompt version not found exception)
    fake_id = uuid.uuid4()
    bad_act = await api_client.post(f"/api/v1/admin/prompts/{fake_id}/activate", headers=h)
    assert bad_act.status_code == 404

    # 4. Dictionary list, get, and activate
    # Create dictionary without activate
    d1 = await api_client.post(
        "/api/v1/admin/dictionary",
        json={"kind": "slang", "entries": {"npo": ["nonprofit"]}, "activate": False},
        headers=h,
    )
    d1_id = d1.json()["id"]
    assert d1.json()["active"] is False

    # List dictionaries by kind (covers list_dictionaries filter by kind)
    list_dicts = await api_client.get("/api/v1/admin/dictionary?kind=slang", headers=h)
    assert list_dicts.status_code == 200
    assert list_dicts.json()["dictionaries"][0]["id"] == d1_id

    # Activate dictionary (covers activate method, deactivate_dictionaries)
    act_dict = await api_client.post(f"/api/v1/admin/dictionary/{d1_id}/activate", headers=h)
    assert act_dict.status_code == 200
    assert act_dict.json()["active"] is True

    # Activate non-existent dictionary (covers not found exception)
    bad_dict = await api_client.post(f"/api/v1/admin/dictionary/{fake_id}/activate", headers=h)
    assert bad_dict.status_code == 404

    # 5. List feedback with type filter (covers list_feedback filter by type)
    fb_list = await api_client.get("/api/v1/admin/feedback?feedback_type=not_helpful", headers=h)
    assert fb_list.status_code == 200

    # 6. Invalid feedback submit (covers error handling for invalid feedback submission)
    bad_fb = await api_client.post(
        "/api/v1/admin/feedback",
        json={"feedback_type": "invalid_type", "question": "q"},
        headers=h,
    )
    assert bad_fb.status_code == 400

    # 7. Model switching and provider check edge cases
    # Rollback non-existent prompt
    bad_roll = await api_client.post(f"/api/v1/admin/prompts/{fake_id}/rollback", headers=h)
    assert bad_roll.status_code == 404

    # Reindex non-existent document
    bad_reindex = await api_client.post(
        f"/api/v1/admin/corpus/documents/{fake_id}/reindex", headers=h
    )
    assert bad_reindex.status_code == 404

    # Governance action not found
    bad_gov = await api_client.post(
        f"/api/v1/admin/governance/documents/{fake_id}/versions/{fake_id}/invalid", headers=h
    )
    assert bad_gov.status_code == 404

    # Evaluation report not found
    bad_eval = await api_client.get(f"/api/v1/admin/evaluation/report/{fake_id}", headers=h)
    assert bad_eval.status_code == 404
