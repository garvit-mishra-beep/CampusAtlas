"""Flashcard and Practice API tests."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from app.learning.flashcard_orchestrator import FlashcardOrchestratorService
from app.learning.practice_orchestrator import PracticeOrchestratorService
from app.services.version_service import VersionService
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import auth_headers
from tests.integration.helpers import make_document, make_version
from tests.learning_fakes import FakeEvidenceRetriever, FakeQuizGenerator, make_evidence

pytestmark = pytest.mark.asyncio

BLOCK_ATTENDANCE = (
    "Students must maintain seventy five percent attendance in every course component "
    "to remain eligible for the final assessment."
)
BLOCK_BINARY = (
    "Students must write a binary search algorithm in Python to retrieve items from a sorted "
    "array in logarithmic time."
)
GOOD_CARD = {
    "front": "Attendance required",
    "back": "75%",
    "explanation": "Students must maintain seventy five percent attendance to remain eligible [1].",
    "bloom": "remember",
}
GOOD_SHORT = {
    "type": "short_answer",
    "prompt": "What complexity is binary search?",
    "correct_answer": "Logarithmic",
    "explanation": "Binary search runs in logarithmic time [2].",
    "bloom": "remember",
}


def _build_app(session_factory, evidence, card_body: str, practice_body: str):
    from app.api.v1.learn import get_flashcard_orchestrator, get_practice_orchestrator
    from app.core.arq import get_arq_pool
    from app.core.config import get_settings as _gs
    from app.core.dependencies import get_session_factory
    from app.core.storage import get_storage_client
    from app.db.session import get_session
    from app.main import create_app
    from fastapi import Depends

    from tests.conftest import FakeArqPool, FakeMinioClient

    _gs.cache_clear()
    app = create_app()

    async def _override_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    def _override_flashcard_orchestrator(
        session=Depends(get_session), settings=Depends(_gs)
    ) -> FlashcardOrchestratorService:
        return FlashcardOrchestratorService(
            session,
            settings=settings,
            retriever=FakeEvidenceRetriever(evidence),
            generator=FakeQuizGenerator(card_body),
            provider_name="fake",
            model="fake",
        )

    def _override_practice_orchestrator(
        session=Depends(get_session), settings=Depends(_gs)
    ) -> PracticeOrchestratorService:
        return PracticeOrchestratorService(
            session,
            settings=settings,
            retriever=FakeEvidenceRetriever(evidence),
            generator=FakeQuizGenerator(practice_body),
            provider_name="fake",
            model="fake",
        )

    app.dependency_overrides[get_session] = _override_session
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_storage_client] = lambda: FakeMinioClient()
    app.dependency_overrides[get_arq_pool] = lambda: FakeArqPool()
    app.dependency_overrides[get_flashcard_orchestrator] = _override_flashcard_orchestrator
    app.dependency_overrides[get_practice_orchestrator] = _override_practice_orchestrator
    return app


@pytest_asyncio.fixture
async def learn_client(session_factory, admin_user):
    async with session_factory() as session:
        doc = await make_document(session, actor_id=admin_user.id)
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        await VersionService(session).publish_version(
            actor_id=admin_user.id, document_id=doc.id, version_id=version.id
        )
        await session.commit()
        dvid = str(version.id)

    evidence = make_evidence([BLOCK_ATTENDANCE, BLOCK_BINARY], document_version_id=dvid)
    app = _build_app(
        session_factory,
        evidence,
        json.dumps([GOOD_CARD]),
        json.dumps([GOOD_SHORT]),
    )
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


def _card_body(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "institution_id": str(uuid.uuid4()),
        "topic": "attendance",
        "count": 3,
    }
    base.update(over)
    return base


def _practice_body(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "institution_id": str(uuid.uuid4()),
        "topic": "binary search",
        "bloom": "remember",
        "count": 3,
        "question_types": ["short_answer"],
    }
    base.update(over)
    return base


async def test_flashcard_api_success(learn_client, admin_user) -> None:
    resp = await learn_client.post(
        "/api/v1/learn/flashcard", json=_card_body(), headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["refused"] is False
    assert len(data["flashcards"]) == 1
    assert data["flashcards"][0]["front"] == "Attendance required"
    assert data["evaluation_id"] is not None

    got = await learn_client.get(
        f"/api/v1/learn/flashcards/{data['artifact_id']}", headers=auth_headers(admin_user)
    )
    assert got.status_code == 200
    assert got.json()["artifact_id"] == data["artifact_id"]


async def test_practice_api_success(learn_client, admin_user) -> None:
    resp = await learn_client.post(
        "/api/v1/learn/practice", json=_practice_body(), headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["refused"] is False
    assert len(data["questions"]) == 1
    assert data["questions"][0]["prompt"] == "What complexity is binary search?"
    assert data["evaluation_id"] is not None

    got = await learn_client.get(
        f"/api/v1/learn/practice/{data['artifact_id']}", headers=auth_headers(admin_user)
    )
    assert got.status_code == 200
    assert got.json()["artifact_id"] == data["artifact_id"]
