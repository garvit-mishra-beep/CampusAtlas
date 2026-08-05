"""index_document ARQ task tests (brief §16) — retry vs terminal handling."""

from __future__ import annotations

import uuid

import pytest
from app.core.config import get_settings
from app.models.enums import ProcessingStatus
from app.repositories.document_version import DocumentVersionRepository
from app.workers.tasks import index_document

from tests.embedding_fixtures import (
    FAKE_DENSE_DIM,
    FAKE_SPARSE_DIM,
    FakeEmbeddingProvider,
    make_chunk,
)
from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


def _settings(**overrides):
    settings = get_settings()
    return settings.model_copy(
        update={
            "embedding": settings.embedding.model_copy(
                update={
                    "dense_dim": FAKE_DENSE_DIM,
                    "sparse_dim": FAKE_SPARSE_DIM,
                    "batch_size": 2,
                    **overrides,
                }
            )
        }
    )


def _ctx(session_factory, provider, *, job_try: int = 1, **setting_overrides):
    return {
        "settings": _settings(**setting_overrides),
        "sessionmaker": session_factory,
        "embedding_provider": provider,
        "job_try": job_try,
    }


async def _seed(session_factory, admin_user, *, chunks: int = 2):
    async with session_factory() as session:
        doc = await make_document(session, actor_id=admin_user.id)
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        session.add_all([make_chunk(document=doc, version=version, index=i) for i in range(chunks)])
        await session.commit()
    return version


async def _status(session_factory, version_id) -> ProcessingStatus:
    async with session_factory() as session:
        version = await DocumentVersionRepository(session).get_by_id(version_id)
        return version.processing_status


async def test_task_indexes_successfully(session_factory, admin_user) -> None:
    version = await _seed(session_factory, admin_user, chunks=3)
    result = await index_document(
        _ctx(session_factory, FakeEmbeddingProvider()),
        document_version_id=str(version.id),
    )
    assert result["status"] == "ready_for_retrieval"
    assert result["chunks_embedded"] == 3
    assert await _status(session_factory, version.id) is ProcessingStatus.READY_FOR_RETRIEVAL


async def test_task_skips_missing_version(session_factory) -> None:
    result = await index_document(
        _ctx(session_factory, FakeEmbeddingProvider()),
        document_version_id=str(uuid.uuid4()),
    )
    assert result["status"] == "skipped"


async def test_task_marks_permanent_failure(session_factory, admin_user) -> None:
    version = await _seed(session_factory, admin_user)
    result = await index_document(
        _ctx(session_factory, FakeEmbeddingProvider(bad_dense=True)),
        document_version_id=str(version.id),
    )
    assert result["status"] == "failed"
    assert result["reason"] == "embedding_validation_error"
    assert await _status(session_factory, version.id) is ProcessingStatus.FAILED


async def test_task_reraises_transient_before_last_attempt(session_factory, admin_user) -> None:
    from app.embedding.errors import EmbeddingGenerationError

    version = await _seed(session_factory, admin_user)
    provider = FakeEmbeddingProvider(fail_times=99)
    # max_retries=1 → max_tries=2. On attempt 1 the batch retry is exhausted and
    # the transient error surfaces; the task re-raises so ARQ schedules attempt 2.
    with pytest.raises(EmbeddingGenerationError):
        await index_document(
            _ctx(session_factory, provider, job_try=1, max_retries=1),
            document_version_id=str(version.id),
        )
    # Not marked failed — a retry is still pending, and the corpus stays mid-flight.
    assert await _status(session_factory, version.id) is ProcessingStatus.EMBEDDING


async def test_task_marks_failed_on_last_transient_attempt(session_factory, admin_user) -> None:
    version = await _seed(session_factory, admin_user)
    provider = FakeEmbeddingProvider(fail_times=99)
    # Attempt 2 of max_tries=2: retries are exhausted, so this is terminal.
    result = await index_document(
        _ctx(session_factory, provider, job_try=2, max_retries=1),
        document_version_id=str(version.id),
    )
    assert result["status"] == "failed"
    assert result["reason"] == "embedding_generation_error"
    assert await _status(session_factory, version.id) is ProcessingStatus.FAILED
