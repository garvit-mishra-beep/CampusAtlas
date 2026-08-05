"""ingest_document ARQ task tests (brief §20) — retry vs terminal handling."""

from __future__ import annotations

import uuid

import pytest
from app.core.config import get_settings
from app.ingestion.errors import EmptyDocumentError, StorageDownloadError
from app.models.enums import ProcessingStatus
from app.repositories.document_version import DocumentVersionRepository
from app.workers.tasks import ingest_document

from tests.conftest import FakeParser
from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


async def _seed(session_factory, admin_user, *, with_file: bool, fake_storage):
    settings = get_settings()
    async with session_factory() as session:
        doc = await make_document(session, actor_id=admin_user.id)
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        await session.commit()
    if with_file:
        fake_storage.put_bytes(settings.storage.bucket, version.file_path, b"%PDF-1.4 data")
    return version


def _ctx(session_factory, fake_storage, parser, *, job_try=1):
    return {
        "settings": get_settings(),
        "sessionmaker": session_factory,
        "storage_client": fake_storage,
        "parser": parser,
        "job_try": job_try,
    }


async def _status(session_factory, version_id) -> ProcessingStatus:
    async with session_factory() as session:
        version = await DocumentVersionRepository(session).get_by_id(version_id)
        return version.processing_status


async def test_task_parses_and_chunks_successfully(
    session_factory, admin_user, fake_storage
) -> None:
    version = await _seed(session_factory, admin_user, with_file=True, fake_storage=fake_storage)
    result = await ingest_document(
        _ctx(session_factory, fake_storage, FakeParser()),
        document_version_id=str(version.id),
        storage_path=version.file_path,
    )
    assert result["status"] == "ready_for_embedding"
    assert await _status(session_factory, version.id) is ProcessingStatus.READY_FOR_EMBEDDING


async def test_task_skips_missing_version(session_factory, fake_storage) -> None:
    result = await ingest_document(
        _ctx(session_factory, fake_storage, FakeParser()),
        document_version_id=str(uuid.uuid4()),
        storage_path="documents/x.pdf",
    )
    assert result["status"] == "skipped"


async def test_task_marks_permanent_failure(session_factory, admin_user, fake_storage) -> None:
    version = await _seed(session_factory, admin_user, with_file=True, fake_storage=fake_storage)
    parser = FakeParser(error=EmptyDocumentError("no text"))
    result = await ingest_document(
        _ctx(session_factory, fake_storage, parser),
        document_version_id=str(version.id),
        storage_path=version.file_path,
    )
    assert result["status"] == "failed"
    assert result["reason"] == "empty_document"
    assert await _status(session_factory, version.id) is ProcessingStatus.FAILED


async def test_task_reraises_transient_before_last_attempt(
    session_factory, admin_user, fake_storage
) -> None:
    version = await _seed(session_factory, admin_user, with_file=False, fake_storage=fake_storage)
    # No file → StorageDownloadError (transient). job_try=1 < max_tries → retry.
    with pytest.raises(StorageDownloadError):
        await ingest_document(
            _ctx(session_factory, fake_storage, FakeParser(), job_try=1),
            document_version_id=str(version.id),
            storage_path=version.file_path,
        )
    # Not yet marked failed — a retry is still pending.
    assert await _status(session_factory, version.id) is ProcessingStatus.PARSING


async def test_task_marks_failed_on_last_transient_attempt(
    session_factory, admin_user, fake_storage
) -> None:
    version = await _seed(session_factory, admin_user, with_file=False, fake_storage=fake_storage)
    max_tries = get_settings().ingestion.max_parse_retries + 1
    result = await ingest_document(
        _ctx(session_factory, fake_storage, FakeParser(), job_try=max_tries),
        document_version_id=str(version.id),
        storage_path=version.file_path,
    )
    assert result["status"] == "failed"
    assert result["reason"] == "storage_download_error"
    assert await _status(session_factory, version.id) is ProcessingStatus.FAILED


async def test_ingest_enqueues_semantic_indexing(session_factory, admin_user, fake_storage) -> None:
    """Phase 4 §16: ingestion ends at READY_FOR_EMBEDDING and hands the version
    to the separate `index_document` job (its own retry budget)."""
    from tests.conftest import FakeArqPool

    version = await _seed(session_factory, admin_user, with_file=True, fake_storage=fake_storage)
    pool = FakeArqPool()
    ctx = _ctx(session_factory, fake_storage, FakeParser())
    ctx["redis"] = pool

    result = await ingest_document(
        ctx, document_version_id=str(version.id), storage_path=version.file_path
    )

    assert result["status"] == "ready_for_embedding"
    assert pool.enqueued == [{"function": "index_document", "document_version_id": str(version.id)}]


async def test_ingest_without_arq_pool_does_not_fail(
    session_factory, admin_user, fake_storage
) -> None:
    version = await _seed(session_factory, admin_user, with_file=True, fake_storage=fake_storage)
    result = await ingest_document(
        _ctx(session_factory, fake_storage, FakeParser()),
        document_version_id=str(version.id),
        storage_path=version.file_path,
    )
    assert result["status"] == "ready_for_embedding"
