"""EmbeddingRepository tests (brief §14) — persistence and vector reuse."""

from __future__ import annotations

import pytest
from app.embedding.inputs import embedding_checksum, embedding_input
from app.embedding.provider import EmbeddingResult
from app.repositories.embedding import EmbeddingRepository

from tests.embedding_fixtures import fake_dense, fake_sparse, make_chunk
from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


async def _seed(db_session, admin_user):
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    return doc, version


async def test_apply_embedding_writes_all_representations(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    repo = EmbeddingRepository(db_session)
    chunk = make_chunk(document=doc, version=version, index=0)
    db_session.add(chunk)
    await repo.flush()

    text = embedding_input(chunk)
    repo.apply_embedding(
        chunk,
        EmbeddingResult(dense=fake_dense(text), sparse=fake_sparse(text), token_count=7),
        model="fake-model",
        version="1",
        checksum=embedding_checksum(text),
    )
    await repo.flush()

    assert chunk.is_embedded
    assert len(chunk.dense_embedding) == 8
    assert chunk.sparse_embedding
    assert chunk.token_count == 7
    assert chunk.embedding_model == "fake-model"
    assert chunk.embedded_at is not None


async def test_vectors_roundtrip_through_the_database(db_session, admin_user) -> None:
    """Dense stays a list[float]; sparse stays a {term_id: weight} mapping with
    integer keys — the portable column types must not corrupt either."""
    doc, version = await _seed(db_session, admin_user)
    chunk = make_chunk(document=doc, version=version, index=0, embedded=True)
    db_session.add(chunk)
    await db_session.commit()
    db_session.expunge_all()

    repo = EmbeddingRepository(db_session)
    (loaded,) = await repo.list_chunks_for_version(version.id)
    assert isinstance(loaded.dense_embedding, list)
    assert all(isinstance(x, float) for x in loaded.dense_embedding)
    assert all(isinstance(k, int) for k in loaded.sparse_embedding)


async def test_counts_embedded_and_pending(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    db_session.add_all(
        [
            make_chunk(document=doc, version=version, index=0, embedded=True),
            make_chunk(document=doc, version=version, index=1),
        ]
    )
    repo = EmbeddingRepository(db_session)
    await repo.flush()

    assert await repo.count_embedded(version.id) == 1
    assert await repo.count_pending(version.id) == 1


# --- reuse ------------------------------------------------------------------


async def test_find_reusable_matches_identical_embedded_text(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    donor = make_chunk(document=doc, version=version, index=0, embedded=True)
    db_session.add(donor)
    await EmbeddingRepository(db_session).flush()

    found = await EmbeddingRepository(db_session).find_reusable(
        checksum=donor.embedding_checksum, model="fake-model", version="1"
    )
    assert found is not None and found.id == donor.id


async def test_find_reusable_ignores_other_model_or_version(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    donor = make_chunk(document=doc, version=version, index=0, embedded=True)
    db_session.add(donor)
    repo = EmbeddingRepository(db_session)
    await repo.flush()

    assert (
        await repo.find_reusable(
            checksum=donor.embedding_checksum, model="other-model", version="1"
        )
        is None
    )
    assert (
        await repo.find_reusable(checksum=donor.embedding_checksum, model="fake-model", version="2")
        is None
    )


async def test_find_reusable_ignores_unembedded_chunks(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    pending = make_chunk(document=doc, version=version, index=0)
    pending.embedding_checksum = "a" * 64
    pending.embedding_model = "fake-model"
    pending.embedding_version = "1"
    db_session.add(pending)
    repo = EmbeddingRepository(db_session)
    await repo.flush()

    assert await repo.find_reusable(checksum="a" * 64, model="fake-model", version="1") is None


async def test_copy_embedding_transfers_every_representation(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user)
    donor = make_chunk(document=doc, version=version, index=0, embedded=True)
    target = make_chunk(document=doc, version=version, index=1)
    db_session.add_all([donor, target])
    repo = EmbeddingRepository(db_session)
    await repo.flush()

    repo.copy_embedding(target, donor)
    await repo.flush()

    assert target.dense_embedding == donor.dense_embedding
    assert target.sparse_embedding == donor.sparse_embedding
    assert target.embedding_checksum == donor.embedding_checksum
    assert target.is_embedded
