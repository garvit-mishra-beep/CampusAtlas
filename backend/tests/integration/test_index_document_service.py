"""IndexDocumentService tests (brief §1, §9, §10) — the indexing orchestrator."""

from __future__ import annotations

import uuid

import pytest
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.embedding.errors import (
    EmbeddingGenerationError,
    EmbeddingValidationError,
    IndexingError,
)
from app.models.enums import ProcessingStatus
from app.repositories.document_version import DocumentVersionRepository
from app.repositories.embedding import EmbeddingRepository
from app.services.index_document_service import IndexDocumentService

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


def _service(db_session, provider=None, **setting_overrides) -> IndexDocumentService:
    return IndexDocumentService(
        db_session,
        settings=_settings(**setting_overrides),
        provider=provider or FakeEmbeddingProvider(),
    )


async def _seed(db_session, admin_user, *, chunks: int = 3, embedded: bool = False):
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    db_session.add_all(
        [
            make_chunk(document=doc, version=version, index=i, embedded=embedded)
            for i in range(chunks)
        ]
    )
    await db_session.flush()
    return doc, version


async def _status(db_session, version_id) -> ProcessingStatus:
    version = await DocumentVersionRepository(db_session).get_by_id(version_id)
    return version.processing_status


async def test_indexes_every_chunk_and_reaches_ready_for_retrieval(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, chunks=3)

    embedded = await _service(db_session).index_version(version.id)

    assert embedded == 3
    assert await _status(db_session, version.id) is ProcessingStatus.READY_FOR_RETRIEVAL

    repo = EmbeddingRepository(db_session)
    assert await repo.count_embedded(version.id) == 3
    assert await repo.count_pending(version.id) == 0


async def test_all_representations_written_together(db_session, admin_user) -> None:
    """Dense, sparse and provenance describe the same chunk revision (brief §9)."""
    _, version = await _seed(db_session, admin_user, chunks=2)
    await _service(db_session).index_version(version.id)

    for chunk in await EmbeddingRepository(db_session).list_chunks_for_version(version.id):
        assert len(chunk.dense_embedding) == FAKE_DENSE_DIM
        assert chunk.sparse_embedding
        assert chunk.token_count and chunk.token_count > 0
        assert chunk.embedding_model == "fake-model"
        assert chunk.embedding_version == "1"
        assert chunk.embedding_checksum and len(chunk.embedding_checksum) == 64
        assert chunk.embedded_at is not None


async def test_batches_respect_configured_size(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, chunks=5)
    provider = FakeEmbeddingProvider()
    await _service(db_session, provider, batch_size=2).index_version(version.id)
    assert [len(b) for b in provider.batches] == [2, 2, 1]


async def test_second_run_skips_everything(db_session, admin_user) -> None:
    """Incremental indexing: a re-run of an unchanged corpus embeds nothing."""
    _, version = await _seed(db_session, admin_user, chunks=3)
    await _service(db_session).index_version(version.id)

    provider = FakeEmbeddingProvider()
    embedded = await _service(db_session, provider).index_version(version.id)
    assert embedded == 0
    assert provider.calls == 0
    assert await _status(db_session, version.id) is ProcessingStatus.READY_FOR_RETRIEVAL


async def test_only_changed_chunks_are_re_embedded(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, chunks=3)
    await _service(db_session).index_version(version.id)

    chunks = await EmbeddingRepository(db_session).list_chunks_for_version(version.id)
    chunks[1].content = "This clause was amended and must be re-embedded."
    await db_session.flush()

    provider = FakeEmbeddingProvider()
    embedded = await _service(db_session, provider, batch_size=8).index_version(version.id)
    assert embedded == 1
    assert provider.batches == [[f"Rules\n\n{chunks[1].content}"]]


async def test_model_upgrade_re_embeds_the_whole_corpus(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, chunks=2)
    await _service(db_session).index_version(version.id)

    upgraded = FakeEmbeddingProvider(model="bge-m4")
    embedded = await _service(db_session, upgraded).index_version(version.id)
    assert embedded == 2

    for chunk in await EmbeddingRepository(db_session).list_chunks_for_version(version.id):
        assert chunk.embedding_model == "bge-m4"


async def test_resume_after_interruption_only_finishes_the_remainder(
    db_session, admin_user
) -> None:
    """Batches are committed as they complete, so the rows are the checkpoint."""
    _, version = await _seed(db_session, admin_user, chunks=4)

    # First run dies on the second batch.
    failing = FakeEmbeddingProvider()
    original = failing.embed_batch

    async def die_after_first(texts):
        if failing.calls >= 1:
            raise EmbeddingGenerationError("interrupted")
        return await original(texts)

    failing.embed_batch = die_after_first  # type: ignore[method-assign]
    with pytest.raises(EmbeddingGenerationError):
        await _service(db_session, failing, batch_size=2, max_retries=0).index_version(version.id)

    # Two chunks survived the interruption; the resume embeds only the rest.
    repo = EmbeddingRepository(db_session)
    assert await repo.count_embedded(version.id) == 2

    resumed = FakeEmbeddingProvider()
    embedded = await _service(db_session, resumed, batch_size=2).index_version(version.id)
    assert embedded == 2
    assert await repo.count_pending(version.id) == 0


# --- failure modes ----------------------------------------------------------


async def test_version_without_chunks_raises(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    with pytest.raises(IndexingError, match="no chunks"):
        await _service(db_session).index_version(version.id)


async def test_unknown_version_raises_not_found(db_session) -> None:
    with pytest.raises(NotFoundError):
        await _service(db_session).index_version(uuid.uuid4())


async def test_invalid_embedding_aborts_before_persistence(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, chunks=2)
    with pytest.raises(EmbeddingValidationError):
        await _service(db_session, FakeEmbeddingProvider(bad_dense=True)).index_version(version.id)
    assert await EmbeddingRepository(db_session).count_embedded(version.id) == 0


async def test_mark_failed_records_the_reason(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, chunks=1)
    service = _service(db_session)
    await service.mark_failed(version.id, EmbeddingValidationError("zero vector"))

    refreshed = await DocumentVersionRepository(db_session).get_by_id(version.id)
    assert refreshed.processing_status is ProcessingStatus.FAILED
    assert refreshed.processing_error == "embedding_validation_error: zero vector"
