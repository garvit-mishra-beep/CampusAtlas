"""Quiz API (`/api/v1/learn`) — POST /quiz and GET /quizzes/{id}.

Uses fake retrieval + generation (real retrieval needs pgvector, unavailable on the
in-memory SQLite used by the suite) by overriding the orchestrator dependency, so
the endpoints run the real orchestrator → registry → evaluation path end-to-end.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from app.learning.quiz_orchestrator import QuizOrchestratorService
from app.learning.registry_service import LearningArtifactRegistry, RegisterInput
from app.learning.registry_types import ArtifactType
from app.services.version_service import VersionService
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import auth_headers
from tests.integration.helpers import make_document, make_version
from tests.learning_fakes import FakeEvidenceRetriever, FakeQuizGenerator, make_evidence, quiz_json

pytestmark = pytest.mark.asyncio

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


def _build_app(session_factory, evidence, body: str):
    from app.api.v1.learn import get_quiz_orchestrator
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

    # Depends() defaults (runtime values) so FastAPI resolves the sub-dependencies
    # without needing to resolve the string annotations that `from __future__` creates.
    def _override_orchestrator(
        session=Depends(get_session), settings=Depends(_gs)
    ) -> QuizOrchestratorService:
        return QuizOrchestratorService(
            session,
            settings=settings,
            retriever=FakeEvidenceRetriever(evidence),
            generator=FakeQuizGenerator(body),
            provider_name="fake",
            model="fake",
        )

    app.dependency_overrides[get_session] = _override_session
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_storage_client] = lambda: FakeMinioClient()
    app.dependency_overrides[get_arq_pool] = lambda: FakeArqPool()
    app.dependency_overrides[get_quiz_orchestrator] = _override_orchestrator
    return app


@pytest_asyncio.fixture
async def learn_client(session_factory, admin_user):
    """A client whose orchestrator is backed by a fake grounded on `admin_user`'s
    active source version, so generated quizzes validate as `valid`."""
    async with session_factory() as session:
        doc = await make_document(session, actor_id=admin_user.id)
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        await VersionService(session).publish_version(
            actor_id=admin_user.id, document_id=doc.id, version_id=version.id
        )
        await session.commit()
        dvid = str(version.id)

    evidence = make_evidence([BLOCK], document_version_id=dvid)
    app = _build_app(session_factory, evidence, quiz_json([GOOD]))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


def _body(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "institution_id": str(uuid.uuid4()),
        "topic": "attendance",
        "count": 3,
    }
    base.update(over)
    return base


async def test_post_quiz_returns_grounded_cited_evaluated(learn_client, admin_user) -> None:
    resp = await learn_client.post(
        "/api/v1/learn/quiz", json=_body(), headers=auth_headers(admin_user)
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["refused"] is False
    assert len(data["questions"]) == 1
    assert data["grounding_score"] > 0
    assert data["citation_coverage"] == 1.0
    assert data["evaluation_id"] is not None
    assert data["lifecycle_status"] == "validated"

    # And it is retrievable by id.
    got = await learn_client.get(
        f"/api/v1/learn/quizzes/{data['artifact_id']}", headers=auth_headers(admin_user)
    )
    assert got.status_code == 200
    assert got.json()["artifact_id"] == data["artifact_id"]


async def test_post_quiz_requires_authentication(learn_client) -> None:
    resp = await learn_client.post("/api/v1/learn/quiz", json=_body())
    assert resp.status_code == 401


async def test_get_unknown_quiz_returns_404(learn_client, admin_user) -> None:
    resp = await learn_client.get(
        f"/api/v1/learn/quizzes/{uuid.uuid4()}", headers=auth_headers(admin_user)
    )
    assert resp.status_code == 404


async def test_post_quiz_refuses_without_evidence(session_factory, admin_user) -> None:
    app = _build_app(session_factory, make_evidence([], sufficient=False), quiz_json([GOOD]))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/learn/quiz", json=_body(), headers=auth_headers(admin_user)
        )
    assert resp.status_code == 200
    assert resp.json()["refused"] is True


async def test_get_quiz_409_when_source_retired(session_factory, admin_user) -> None:
    # Register a quiz artifact citing an active version, then retire the version.
    async with session_factory() as session:
        doc = await make_document(session, actor_id=admin_user.id)
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        vs = VersionService(session)
        await vs.publish_version(actor_id=admin_user.id, document_id=doc.id, version_id=version.id)
        reg = LearningArtifactRegistry(session)
        r = await reg.register(
            RegisterInput(
                artifact_type=ArtifactType.QUIZ,
                logical_key="quiz:x",
                institution_id=uuid.uuid4(),
                corpus_version="c1",
                prompt_version="quiz-v1",
                generator_version="g1",
                payload={"questions": []},
                source_document_version_ids=[str(version.id)],
                topic="attendance",
            )
        )
        artifact_id = str(r.artifact.id)
        await vs.retire_version(actor_id=admin_user.id, document_id=doc.id, version_id=version.id)
        await session.commit()

    app = _build_app(session_factory, make_evidence([BLOCK]), quiz_json([GOOD]))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            f"/api/v1/learn/quizzes/{artifact_id}", headers=auth_headers(admin_user)
        )
    assert resp.status_code == 409
