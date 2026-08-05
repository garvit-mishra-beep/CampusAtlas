"""Flashcard Orchestrator integration tests."""

from __future__ import annotations

import json
import uuid
import pytest

from app.core.config import get_settings
from app.learning.flashcard_orchestrator import FlashcardGenerationRequest, FlashcardOrchestratorService
from app.learning.registry_cache import InMemoryArtifactCache
from app.learning.types import Difficulty
from app.services.version_service import VersionService

from tests.integration.helpers import make_document, make_version
from tests.learning_fakes import FakeEvidenceRetriever, FakeQuizGenerator, make_evidence

pytestmark = pytest.mark.asyncio

INSTITUTION = uuid.uuid4()
BLOCK = (
    "Students must maintain seventy five percent attendance in every course component "
    "to remain eligible for the final assessment."
)
GOOD_CARD = {
    "front": "Attendance required",
    "back": "75%",
    "explanation": "Students must maintain seventy five percent attendance to remain eligible [1].",
    "bloom": "remember",
}
UNGROUNDED_CARD = {
    "front": "Capital of France",
    "back": "Paris",
    "explanation": "The capital of France is Paris and it is beautiful [1].",
    "bloom": "remember",
}
FABRICATED_CARD = {
    **GOOD_CARD,
    "front": "Fabricated?",
    "explanation": "Seventy five percent attendance [9].",
}


def _request(**over: object) -> FlashcardGenerationRequest:
    base: dict[str, object] = {
        "institution_id": INSTITUTION,
        "topic": "attendance",
        "count": 3,
        "difficulty": Difficulty.MEDIUM,
    }
    base.update(over)
    return FlashcardGenerationRequest(**base)  # type: ignore[arg-type]


def _orch(session, evidence, generator, *, cache=None) -> FlashcardOrchestratorService:
    return FlashcardOrchestratorService(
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


def flashcard_json(cards: list[dict[str, object]]) -> str:
    return json.dumps(cards)


async def test_flashcard_success_grounded_cited_persisted(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        orch = _orch(session, evidence, FakeQuizGenerator(flashcard_json([GOOD_CARD])))
        result = await orch.generate_flashcards(_request())

        assert result.artifact is not None
        assert result.deduplicated is False
        assert result.evaluation_id is not None
        assert result.artifact.status == "valid"
        assert result.artifact.lifecycle_state == "validated"
        assert len(result.artifact.payload["flashcards"]) == 1
        assert result.artifact.citation_coverage == 1.0


async def test_flashcard_refuses_when_no_evidence(session_factory) -> None:
    async with session_factory() as session:
        evidence = make_evidence([], sufficient=False)
        orch = _orch(session, evidence, FakeQuizGenerator(flashcard_json([GOOD_CARD])))
        result = await orch.generate_flashcards(_request())
        assert result.artifact is None
        assert result.deck is not None and result.deck.refused is True
        assert result.deck.reason == "refused_no_evidence"


async def test_flashcard_refuses_when_all_rejected(session_factory) -> None:
    async with session_factory() as session:
        evidence = make_evidence([BLOCK])
        orch = _orch(session, evidence, FakeQuizGenerator(flashcard_json([FABRICATED_CARD])))
        result = await orch.generate_flashcards(_request())
        assert result.artifact is None
        assert result.deck is not None and result.deck.reason == "refused_all_rejected"


async def test_flashcard_grounding_rejections(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        orch = _orch(
            session,
            evidence,
            FakeQuizGenerator(flashcard_json([GOOD_CARD, UNGROUNDED_CARD, FABRICATED_CARD])),
        )
        result = await orch.generate_flashcards(_request())
        assert result.artifact is not None
        assert len(result.artifact.payload["flashcards"]) == 1


async def test_flashcard_duplicates_dropped(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        orch = _orch(session, evidence, FakeQuizGenerator(flashcard_json([GOOD_CARD, GOOD_CARD])))
        result = await orch.generate_flashcards(_request())
        assert result.artifact is not None
        assert len(result.artifact.payload["flashcards"]) == 1


async def test_flashcard_cache_hit(session_factory, admin_user) -> None:
    async with session_factory() as session:
        dvid = await _active_version(session, admin_user)
        evidence = make_evidence([BLOCK], document_version_id=dvid)
        gen = FakeQuizGenerator(flashcard_json([GOOD_CARD]))
        cache = InMemoryArtifactCache()
        orch = _orch(session, evidence, gen, cache=cache)
        await orch.generate_flashcards(_request())
        r2 = await orch.generate_flashcards(_request())
        assert gen.calls == 1
        assert r2.deduplicated is True
        assert r2.deck is None and r2.artifact is not None
