"""IndexingService (brief §9, §15) — persist representations and verify the index.

Persistence writes dense, sparse and provenance for a chunk together, and the
caller commits per batch, so a chunk is never left half-indexed. The full-text
vector needs no write at all: it is a Postgres GENERATED column, so it is
produced by the same statement that writes `content` and cannot drift from it.

Verification therefore asks one question — "did every chunk end up with all three
representations?" — and refuses to declare the corpus indexed otherwise.
"""

from __future__ import annotations

import uuid

from app.core.logging import get_logger
from app.embedding.errors import IndexingError
from app.repositories.embedding import EmbeddingRepository
from app.repositories.index import IndexRepository
from app.services.embedding_service import EmbeddedChunk

_logger = get_logger(__name__)


class IndexingService:
    def __init__(self, embeddings: EmbeddingRepository, index: IndexRepository) -> None:
        self._embeddings = embeddings
        self._index = index

    async def persist_batch(
        self, embedded: list[EmbeddedChunk], *, model: str, version: str
    ) -> None:
        for item in embedded:
            self._embeddings.apply_embedding(
                item.chunk,
                item.result,
                model=model,
                version=version,
                checksum=item.checksum,
            )
        await self._embeddings.flush()

    async def verify(self, version_id: uuid.UUID) -> None:
        """Refuse to mark a corpus indexed unless every chunk carries every
        representation (brief §9, §11)."""

        pending = await self._embeddings.count_pending(version_id)
        if pending:
            raise IndexingError(f"{pending} chunk(s) of version {version_id} have no embedding.")

        missing_fts = await self._index.find_chunks_missing_search_vector(version_id)
        if missing_fts:
            raise IndexingError(
                f"{len(missing_fts)} chunk(s) of version {version_id} have no full-text vector."
            )

        _logger.info(
            "index verified",
            extra={
                "document_version_id": str(version_id),
                "fts_verified": self._index.supports_fts,
            },
        )
