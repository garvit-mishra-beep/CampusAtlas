"""EmbeddingService (brief §15) — embed a set of chunks and validate the results.

Owns the mapping from a `Chunk` to the exact text embedded (the Phase 3C
contract) and the checksum that makes indexing reproducible. It embeds whatever
list it is given in a single provider pass; deciding *which* chunks and *how
many at a time* belongs to IncrementalIndexService and BatchEmbeddingService.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import EmbeddingSettings
from app.embedding.inputs import embedding_checksum, embedding_input
from app.embedding.provider import EmbeddingProvider, EmbeddingResult
from app.models.chunk import Chunk
from app.services.embedding_validation_service import EmbeddingValidationService


@dataclass(frozen=True, slots=True)
class EmbeddedChunk:
    """A chunk paired with its validated representations, ready to persist."""

    chunk: Chunk
    result: EmbeddingResult
    checksum: str


class EmbeddingService:
    def __init__(
        self,
        provider: EmbeddingProvider,
        settings: EmbeddingSettings,
        validator: EmbeddingValidationService | None = None,
    ) -> None:
        self._provider = provider
        self._settings = settings
        self._validator = validator or EmbeddingValidationService(settings)

    async def embed(self, chunks: list[Chunk]) -> list[EmbeddedChunk]:
        """Embed `chunks` in one provider pass. Every result is validated before
        it is returned — an invalid embedding never reaches persistence."""

        if not chunks:
            return []

        texts = [embedding_input(chunk) for chunk in chunks]
        results = await self._provider.embed_batch(texts)

        embedded: list[EmbeddedChunk] = []
        for chunk, text, result in zip(chunks, texts, results, strict=True):
            checksum = embedding_checksum(text)
            self._validator.validate(result)
            embedded.append(EmbeddedChunk(chunk=chunk, result=result, checksum=checksum))
        return embedded
