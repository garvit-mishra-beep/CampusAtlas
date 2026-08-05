"""Learning Artifact Registry — registration, dedup, versions, lifecycle, governance."""

from __future__ import annotations

import uuid
from dataclasses import replace

import pytest
from app.learning.registry_cache import InMemoryArtifactCache
from app.learning.registry_repository import ArtifactFilter
from app.learning.registry_service import (
    IllegalLifecycleTransition,
    LearningArtifactRegistry,
    RegisterInput,
)
from app.learning.registry_types import ArtifactLifecycleState, ArtifactType
from app.services.version_service import VersionService

from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio

INSTITUTION = uuid.uuid4()


def _input(**over: object) -> RegisterInput:
    base: dict[str, object] = {
        "artifact_type": ArtifactType.QUIZ,
        "logical_key": "quiz:attendance:medium",
        "institution_id": INSTITUTION,
        "corpus_version": "c1",
        "prompt_version": "quiz-v1",
        "generator_version": "g1",
        "payload": {"questions": [{"prompt": "Q1", "answer": "A1"}]},
        "grounding_score": 0.9,
        "citation_coverage": 1.0,
        "topic": "attendance",
        "difficulty": "medium",
    }
    base.update(over)
    return RegisterInput(**base)  # type: ignore[arg-type]


async def test_register_is_idempotent_deduplicates(session_factory) -> None:
    async with session_factory() as session:
        reg = LearningArtifactRegistry(session)
        r1 = await reg.register(_input())
        r2 = await reg.register(_input())  # identical inputs → same version
        assert r1.version == r2.version
        assert r1.deduplicated is False
        assert r2.deduplicated is True
        assert r1.artifact.id == r2.artifact.id


async def test_different_evidence_produces_new_version(session_factory) -> None:
    async with session_factory() as session:
        reg = LearningArtifactRegistry(session)
        a = _input(payload={"questions": [{"prompt": "Q1", "answer": "A1"}]})
        b = replace(a, payload={"questions": [{"prompt": "Q1", "answer": "A2"}]})
        await reg.register(a)
        await reg.register(b)
        versions = await reg.versions("quiz:attendance:medium")
        assert len({v.version for v in versions}) == 2


async def test_list_filters_and_paginates(session_factory) -> None:
    async with session_factory() as session:
        reg = LearningArtifactRegistry(session)
        await reg.register(_input(logical_key="lk-a", payload={"q": 1}))
        await reg.register(_input(logical_key="lk-b", payload={"q": 2}))
        rows, total = await reg.list_artifacts(
            ArtifactFilter(institution_id=INSTITUTION, artifact_type="quiz"), limit=1
        )
        assert total == 2
        assert len(rows) == 1


async def test_lifecycle_rejects_illegal_and_audits_legal(session_factory) -> None:
    async with session_factory() as session:
        reg = LearningArtifactRegistry(session)
        r = await reg.register(_input())
        assert r.artifact.lifecycle_state == ArtifactLifecycleState.DRAFT.value

        with pytest.raises(IllegalLifecycleTransition):
            await reg.transition(r.artifact.id, ArtifactLifecycleState.PUBLISHED)  # draft→published

        await reg.transition(r.artifact.id, ArtifactLifecycleState.VALIDATED)  # legal
        events = await reg.events(r.artifact.id)
        assert any(e.action == "transition" and e.to_state == "validated" for e in events)


async def test_validate_and_governance_inheritance(session_factory, admin_user) -> None:
    async with session_factory() as session:
        # A published (active) source version.
        doc = await make_document(session, actor_id=admin_user.id)
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        vs = VersionService(session)
        await vs.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=version.id)

        reg = LearningArtifactRegistry(session)
        r = await reg.register(_input(source_document_version_ids=[str(version.id)]))
        validated = await reg.validate(
            r.artifact.id,
            evaluation_id="eval-1",
            evaluation_result={"score": 1.0},
            quality_passed=True,
        )
        assert validated.status == "valid"
        assert validated.lifecycle_state == ArtifactLifecycleState.VALIDATED.value

        # Retire the source → the artifact must be invalidated (never served from retired content).
        await vs.retire_version(actor_id=admin_user.id, document_id=doc.id, version_id=version.id)
        reconciled = await reg.reconcile_governance(r.artifact.id)
        assert reconciled.status == "invalid"


async def test_validate_fails_quality_marks_invalid(session_factory) -> None:
    async with session_factory() as session:
        reg = LearningArtifactRegistry(session)
        r = await reg.register(_input())
        validated = await reg.validate(
            r.artifact.id,
            evaluation_id="eval-2",
            evaluation_result={"score": 0.1},
            quality_passed=False,
        )
        assert validated.status == "invalid"
        assert validated.lifecycle_state == ArtifactLifecycleState.DRAFT.value  # not promoted


async def test_register_with_cache_and_get(session_factory) -> None:
    async with session_factory() as session:
        cache = InMemoryArtifactCache()
        reg = LearningArtifactRegistry(session, cache=cache)
        r = await reg.register(_input(evaluation_version="ev1"))
        fetched = await reg.get(r.artifact.id)
        assert fetched is not None and fetched.version == r.version


async def test_list_supports_every_filter_dimension(session_factory) -> None:
    async with session_factory() as session:
        reg = LearningArtifactRegistry(session)
        await reg.register(_input(bloom="understand", course="CS101"))
        for f in (
            ArtifactFilter(lifecycle_state="draft"),
            ArtifactFilter(status="pending"),
            ArtifactFilter(difficulty="medium"),
            ArtifactFilter(bloom="understand"),
            ArtifactFilter(course="CS101"),
            ArtifactFilter(topic="attendance"),
        ):
            _rows, total = await reg.list_artifacts(f)
            assert total >= 1


async def test_transition_missing_artifact_raises(session_factory) -> None:
    async with session_factory() as session:
        reg = LearningArtifactRegistry(session)
        with pytest.raises(LookupError):
            await reg.transition(uuid.uuid4(), ArtifactLifecycleState.VALIDATED)


async def test_governance_invalidates_on_malformed_source(session_factory) -> None:
    async with session_factory() as session:
        reg = LearningArtifactRegistry(session)
        r = await reg.register(_input(source_document_version_ids=["not-a-uuid"]))
        reconciled = await reg.reconcile_governance(r.artifact.id)
        assert reconciled.status == "invalid"
