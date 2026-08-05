"""Deterministic fake embedding provider + builders for Phase 4 tests.

The pipeline (planning, batching, retry, validation, persistence, worker) must be
testable without torch or model weights. `FakeEmbeddingProvider` produces stable,
valid, unit-normalized vectors derived from a hash of the text, so identical text
always embeds identically — which is exactly the property incremental indexing
relies on.
"""

from __future__ import annotations

import hashlib
import math
import uuid
from datetime import UTC, datetime

from app.core.config import EmbeddingSettings, get_settings
from app.embedding.errors import EmbeddingGenerationError
from app.embedding.provider import EmbeddingProvider, EmbeddingResult
from app.models.chunk import Chunk
from app.models.enums import ChunkType

# Small dims keep tests fast; the real ones live in configuration.
FAKE_DENSE_DIM = 8
FAKE_SPARSE_DIM = 1000


def embedding_settings(**overrides: object) -> EmbeddingSettings:
    base = get_settings().embedding.model_copy(
        update={"dense_dim": FAKE_DENSE_DIM, "sparse_dim": FAKE_SPARSE_DIM, "batch_size": 2}
    )
    return base.model_copy(update=overrides) if overrides else base


def _digest(text: str) -> bytes:
    return hashlib.sha256(text.encode("utf-8")).digest()


def fake_dense(text: str, dim: int = FAKE_DENSE_DIM) -> list[float]:
    raw = _digest(text)
    vector = [((raw[i % len(raw)] + 1) / 256.0) for i in range(dim)]
    norm = math.sqrt(sum(x * x for x in vector))
    return [x / norm for x in vector]


def fake_sparse(text: str, dim: int = FAKE_SPARSE_DIM) -> dict[int, float]:
    raw = _digest(text)
    return {(raw[i] * 3 + i) % dim: round((raw[i] + 1) / 256.0, 6) for i in range(4)}


class FakeEmbeddingProvider(EmbeddingProvider):
    """Deterministic stand-in for `BGEM3Provider`.

    `fail_times` makes the first N `embed_batch` calls raise a *transient*
    generation error, so batch retry and worker retry can be exercised.
    """

    def __init__(
        self,
        *,
        model: str = "fake-model",
        version: str = "1",
        dense_dim: int = FAKE_DENSE_DIM,
        sparse_dim: int = FAKE_SPARSE_DIM,
        fail_times: int = 0,
        bad_dense: bool = False,
    ) -> None:
        self._model = model
        self._version = version
        self._dense_dim = dense_dim
        self._sparse_dim = sparse_dim
        self._fail_times = fail_times
        self._bad_dense = bad_dense
        self.calls = 0
        self.batches: list[list[str]] = []

    @property
    def name(self) -> str:
        return self._model

    @property
    def version(self) -> str:
        return self._version

    @property
    def dense_dim(self) -> int:
        return self._dense_dim

    @property
    def sparse_dim(self) -> int:
        return self._sparse_dim

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        self.calls += 1
        if self._fail_times >= self.calls:
            raise EmbeddingGenerationError("simulated transient provider failure")
        self.batches.append(list(texts))
        return [
            EmbeddingResult(
                dense=(
                    [0.0] * self._dense_dim
                    if self._bad_dense
                    else fake_dense(text, self._dense_dim)
                ),
                sparse=fake_sparse(text, self._sparse_dim),
                token_count=max(1, len(text) // 4),
            )
            for text in texts
        ]


def make_chunk(
    *,
    document,
    version,
    index: int,
    content: str | None = None,
    heading_path: list[str] | None = None,
    embedded: bool = False,
    model: str = "fake-model",
    embedding_version: str = "1",
) -> Chunk:
    body = content or f"Institutional clause number {index} of the regulations."
    chunk = Chunk(
        id=uuid.uuid4(),
        document_id=document.id,
        document_version_id=version.id,
        chunk_index=index,
        section_path="1",
        section_heading="Rules",
        parent_section=None,
        heading_path=heading_path if heading_path is not None else ["Rules"],
        chunk_type=ChunkType.PARAGRAPH,
        content=body,
        start_element=index,
        end_element=index,
        references_section=[],
        institution_id=document.institution_id,
        department=document.department,
        language=document.language,
        source_priority=document.priority_tier,
        effective_date=version.effective_date,
        lifecycle_status_at_ingest=version.lifecycle_status,
        char_count=len(body),
        token_estimate=max(1, len(body) // 4),
        content_hash=hashlib.sha256(body.encode()).hexdigest(),
    )
    if embedded:
        from app.embedding.inputs import embedding_checksum, embedding_input

        text = embedding_input(chunk)
        chunk.dense_embedding = fake_dense(text)
        chunk.sparse_embedding = fake_sparse(text)
        chunk.token_count = max(1, len(text) // 4)
        chunk.embedding_model = model
        chunk.embedding_version = embedding_version
        chunk.embedding_checksum = embedding_checksum(text)
        chunk.embedded_at = datetime.now(UTC)
    return chunk
