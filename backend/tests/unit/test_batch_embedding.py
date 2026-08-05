"""EmbeddingService + BatchEmbeddingService (brief §3, §7, §19)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from app.embedding.errors import EmbeddingGenerationError, EmbeddingValidationError
from app.embedding.inputs import embedding_checksum, embedding_input
from app.models.enums import LifecycleStatus
from app.services.batch_embedding_service import BatchEmbeddingService
from app.services.embedding_service import EmbeddingService

from tests.embedding_fixtures import (
    FakeEmbeddingProvider,
    embedding_settings,
    make_chunk,
)

pytestmark = pytest.mark.asyncio

_DOC = SimpleNamespace(
    id=uuid.uuid4(),
    institution_id=uuid.uuid4(),
    department="Registrar",
    language="en",
    priority_tier=2,
)
_VER = SimpleNamespace(
    id=uuid.uuid4(),
    effective_date=datetime(2026, 1, 1, tzinfo=UTC),
    lifecycle_status=LifecycleStatus.DRAFT,
)


def _chunks(n: int):
    return [make_chunk(document=_DOC, version=_VER, index=i) for i in range(n)]


def _embedding_service(provider=None, **setting_overrides) -> EmbeddingService:
    settings = embedding_settings(**setting_overrides)
    return EmbeddingService(provider or FakeEmbeddingProvider(), settings)


# --- EmbeddingService -------------------------------------------------------


async def test_embed_returns_one_result_per_chunk_in_order() -> None:
    chunks = _chunks(3)
    embedded = await _embedding_service().embed(chunks)
    assert [e.chunk.id for e in embedded] == [c.id for c in chunks]


async def test_embed_empty_list_does_not_call_provider() -> None:
    provider = FakeEmbeddingProvider()
    assert await _embedding_service(provider).embed([]) == []
    assert provider.calls == 0


async def test_embed_uses_contextualized_text_and_records_its_checksum() -> None:
    provider = FakeEmbeddingProvider()
    chunk = make_chunk(document=_DOC, version=_VER, index=0, heading_path=["Rules", "Attendance"])
    embedded = await _embedding_service(provider).embed([chunk])

    expected_text = embedding_input(chunk)
    assert provider.batches[0] == [expected_text]
    assert expected_text.startswith("Rules > Attendance")
    assert embedded[0].checksum == embedding_checksum(expected_text)


async def test_invalid_embedding_never_reaches_persistence() -> None:
    provider = FakeEmbeddingProvider(bad_dense=True)  # zero vector
    with pytest.raises(EmbeddingValidationError):
        await _embedding_service(provider).embed(_chunks(1))


async def test_single_provider_pass_per_call() -> None:
    provider = FakeEmbeddingProvider()
    await _embedding_service(provider).embed(_chunks(5))
    assert provider.calls == 1  # not one call per chunk


# --- BatchEmbeddingService --------------------------------------------------


def _batcher(provider, **setting_overrides) -> BatchEmbeddingService:
    settings = embedding_settings(**setting_overrides)
    return BatchEmbeddingService(EmbeddingService(provider, settings), settings)


async def _drain(batcher, chunks) -> list[list]:
    return [
        batch async for batch in batcher.stream(chunks, document_version_id="v", model="fake-model")
    ]


async def test_streams_in_configured_batch_size() -> None:
    provider = FakeEmbeddingProvider()
    batches = await _drain(_batcher(provider, batch_size=2), _chunks(5))
    assert [len(b) for b in batches] == [2, 2, 1]
    assert provider.calls == 3


async def test_batch_size_of_one_still_works() -> None:
    batches = await _drain(_batcher(FakeEmbeddingProvider(), batch_size=1), _chunks(3))
    assert [len(b) for b in batches] == [1, 1, 1]


async def test_zero_batch_size_is_clamped_to_one() -> None:
    batches = await _drain(_batcher(FakeEmbeddingProvider(), batch_size=0), _chunks(2))
    assert [len(b) for b in batches] == [1, 1]


async def test_empty_input_yields_no_batches() -> None:
    assert await _drain(_batcher(FakeEmbeddingProvider()), []) == []


async def test_transient_batch_failure_is_retried_in_place() -> None:
    provider = FakeEmbeddingProvider(fail_times=1)
    batches = await _drain(_batcher(provider, batch_size=4, max_retries=2), _chunks(2))
    assert len(batches) == 1
    assert provider.calls == 2  # one failure, one success


async def test_batch_failure_propagates_once_retries_are_exhausted() -> None:
    provider = FakeEmbeddingProvider(fail_times=5)
    with pytest.raises(EmbeddingGenerationError):
        await _drain(_batcher(provider, batch_size=4, max_retries=1), _chunks(2))
    assert provider.calls == 2  # initial attempt + one retry


async def test_generation_error_is_transient_so_the_worker_retries() -> None:
    assert EmbeddingGenerationError("x").transient is True
    assert EmbeddingValidationError("x").transient is False
