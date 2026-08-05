"""Practice Orchestrator integration tests."""

from __future__ import annotations

import json
import uuid
import pytest

from app.core.config import get_settings
from app.learning.practice_orchestrator import PracticeGenerationRequest, PracticeOrchestratorService
from app.learning.registry_cache import InMemoryArtifactCache
from app.learning.types import BloomLevel, QuestionType
from app.services.version_service import VersionService

from tests.integration.helpers import make_document, make_version
from tests.learning_fakes import FakeEvidenceRetriever, FakeQuizGenerator, make_evidence

pytestmark = pytest.mark.asyncio

INSTITUTION = uuid.uuid4()
BLOCK = (
    "Students must write a binary search algorithm in Python to retrieve items from a sorted "
    "array in logarithmic time."
)
GOOD_SHORT = {
    "type": "short_answer",
    "prompt": "What complexity is binary search?",
    "correct_answer": "Logarithmic",
    "explanation": "Binary search runs in logarithmic time [1].",
    "bloom": "remember",
}
GOOD_CODING = {
    "type": "coding",
    "prompt": "Write a binary search function.",
    "correct_answer": "def binary_search(arr, val):\n    pass",
    "code_template": "def binary_search(arr, val):\n    # TODO",
    "test_cases": "assert binary_search([1, 2], 2) == 1",
    "explanation": "We can write binary search in Python to search sorted arrays in logarithmic time [1].",
    "bloom": "create",
}
BAD_CODING = {
    **GOOD_CODING,
    "prompt": "Bad Coding?",
    "code_template": None,  # invalid: missing template
}


def _request(**over: object) -> PracticeGenerationRequest:
    base: dict[str, object] = {
        "institution_id": INSTITUTION,
        "topic": "binary search",
        "bloom": BloomLevel.REMEMBER,
        "count": 3,
        "question_types": (QuestionType.SHORT_ANSWER, QuestionType.CODING),
    }
    base.update(over)
    return PracticeGenerationRequest(**base)  # type: ignore[arg-type]


def _orch(session, evidence, generator, *, cache=None) -> PracticeOrchestratorService:
    return PracticeOrchestratorService(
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


def practice_json(questions: list[dict[str, object]]) -> str:
    return json.dumps(questions)


async def test_practice_success_short_and_coding(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        orch = _orch(session, evidence, FakeQuizGenerator(practice_json([GOOD_SHORT, GOOD_CODING])))
        result = await orch.generate_practice(_request())

        assert result.practice is not None
        assert result.deduplicated is False
        assert result.evaluation_id is not None
        assert result.artifact.status == "valid"
        assert result.artifact.lifecycle_state == "validated"
        assert len(result.artifact.payload["questions"]) == 2
        assert result.artifact.citation_coverage == 1.0

        # Check coding question fields are parsed
        coding = [q for q in result.artifact.payload["questions"] if q["type"] == "coding"][0]
        assert coding["code_template"] == GOOD_CODING["code_template"]
        assert coding["test_cases"] == GOOD_CODING["test_cases"]


async def test_practice_rejects_bad_coding(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        orch = _orch(session, evidence, FakeQuizGenerator(practice_json([BAD_CODING])))
        result = await orch.generate_practice(_request())
        assert result.artifact is None
        assert result.practice is not None and result.practice.reason == "refused_all_rejected"
