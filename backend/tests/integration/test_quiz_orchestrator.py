"""Quiz Orchestrator — the full pipeline (fakes for retrieval + generation).

Covers: success (grounded/cited/evaluated/persisted), no-evidence refusal,
all-rejected refusal, grounding rejection, citation rejection, duplicate detection,
registry deduplication, cache hit, and evaluation/governance integration.
"""

from __future__ import annotations

import uuid

import pytest
from app.core.config import get_settings
from app.learning.quiz_orchestrator import QuizGenerationRequest, QuizOrchestratorService
from app.learning.registry_cache import InMemoryArtifactCache
from app.learning.types import Difficulty, QuestionType
from app.services.version_service import VersionService

from tests.integration.helpers import make_document, make_version
from tests.learning_fakes import FakeEvidenceRetriever, FakeQuizGenerator, make_evidence, quiz_json

pytestmark = pytest.mark.asyncio

INSTITUTION = uuid.uuid4()
BLOCK = (
    "Students must maintain seventy five percent attendance in every course component "
    "to remain eligible for the final assessment."
)
GOOD = {
    "type": "multiple_choice",
    "prompt": "Minimum attendance to sit the final?",
    "correct_answer": "75%",
    "options": [{"id": "a", "text": "75%"}, {"id": "b", "text": "50%"}],
    "explanation": "Students must maintain seventy five percent attendance to remain eligible [1].",
    "bloom": "understand",
}
UNGROUNDED = {
    "type": "short_answer",
    "prompt": "Capital?",
    "correct_answer": "Paris",
    "explanation": "The capital of France is Paris and it is beautiful [1].",
    "bloom": "remember",
}
FABRICATED = {
    **GOOD,
    "prompt": "Fabricated?",
    "explanation": "Seventy five percent attendance [9].",
}


def _request(**over: object) -> QuizGenerationRequest:
    base: dict[str, object] = {
        "institution_id": INSTITUTION,
        "topic": "attendance",
        "count": 3,
        "difficulty": Difficulty.MEDIUM,
        "question_types": (QuestionType.MULTIPLE_CHOICE,),
    }
    base.update(over)
    return QuizGenerationRequest(**base)  # type: ignore[arg-type]


def _orch(session, evidence, generator, *, cache=None) -> QuizOrchestratorService:
    return QuizOrchestratorService(
        session,
        settings=get_settings(),
        retriever=FakeEvidenceRetriever(evidence),
        generator=generator,
        provider_name="fake",
        model="fake",
        cache=cache,
    )


async def _active_version(session, admin_user) -> str:
    doc = await make_document(session, actor_id=admin_user.id)
    version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
    await VersionService(session).publish_version(
        actor_id=admin_user.id, document_id=doc.id, version_id=version.id
    )
    return str(version.id)


async def test_success_grounded_cited_evaluated_persisted(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        orch = _orch(session, evidence, FakeQuizGenerator(quiz_json([GOOD])))
        result = await orch.generate_quiz(_request())

        assert result.artifact is not None
        assert result.deduplicated is False
        assert result.evaluation_id is not None
        assert result.artifact.status == "valid"  # grounded + cited + governance ok
        assert result.artifact.lifecycle_state == "validated"
        assert len(result.artifact.payload["questions"]) == 1
        assert result.artifact.citation_coverage == 1.0


async def test_refuses_when_no_evidence(session_factory) -> None:
    async with session_factory() as session:
        evidence = make_evidence([], sufficient=False)
        orch = _orch(session, evidence, FakeQuizGenerator(quiz_json([GOOD])))
        result = await orch.generate_quiz(_request())
        assert result.artifact is None
        assert result.quiz is not None and result.quiz.refused is True
        assert result.quiz.reason == "no_evidence"


async def test_refuses_when_all_questions_rejected(session_factory) -> None:
    async with session_factory() as session:
        evidence = make_evidence([BLOCK])
        orch = _orch(session, evidence, FakeQuizGenerator(quiz_json([FABRICATED])))
        result = await orch.generate_quiz(_request())
        assert result.artifact is None  # no unsupported quiz reaches the client
        assert result.quiz is not None and result.quiz.reason == "all_rejected"


async def test_grounding_and_citation_rejections_are_counted(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        # one good, one ungrounded, one fabricated-citation
        orch = _orch(
            session, evidence, FakeQuizGenerator(quiz_json([GOOD, UNGROUNDED, FABRICATED]))
        )
        result = await orch.generate_quiz(_request())
        assert result.artifact is not None
        assert len(result.artifact.payload["questions"]) == 1  # only the grounded one survives


async def test_duplicate_questions_are_dropped(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        orch = _orch(session, evidence, FakeQuizGenerator(quiz_json([GOOD, GOOD])))
        result = await orch.generate_quiz(_request())
        assert result.artifact is not None
        assert len(result.artifact.payload["questions"]) == 1  # duplicate dropped


async def test_registry_deduplicates_identical_requests(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        gen = FakeQuizGenerator(quiz_json([GOOD]))
        orch = _orch(session, evidence, gen)
        r1 = await orch.generate_quiz(_request())
        r2 = await orch.generate_quiz(_request())
        assert gen.calls == 2  # regenerated (no cache), but…
        assert r2.deduplicated is True  # …registry returned the same artifact
        assert r1.artifact is not None and r2.artifact is not None
        assert r1.artifact.id == r2.artifact.id


async def test_cache_hit_skips_generation(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        gen = FakeQuizGenerator(quiz_json([GOOD]))
        cache = InMemoryArtifactCache()
        orch = _orch(session, evidence, gen, cache=cache)
        await orch.generate_quiz(_request())  # miss → generates + caches
        r2 = await orch.generate_quiz(_request())  # hit → skips generation
        assert gen.calls == 1  # generation NOT called the second time
        assert r2.deduplicated is True
        assert r2.quiz is None and r2.artifact is not None
