"""IncrementalIndexService (brief §8, §15) — decide what actually needs embedding.

Three outcomes per chunk:

* **skip**   — already embedded with the configured model+version, and its
  embedded text still hashes to the stored checksum. Nothing to do.
* **reuse**  — not embedded, but some other chunk already embedded *the exact
  same text* under the same model+version. Copy its vectors.
* **embed**  — genuinely new or genuinely changed.

Reuse is what keeps re-chunking cheap. Phase 3C regenerates chunk rows wholesale
(new UUIDs) whenever a document is re-chunked, so without it every re-chunk would
re-embed an entire document even if a single paragraph moved. It is also what
makes a model *upgrade* honest: change the model or version, and every chunk's
staleness key stops matching, so the corpus re-indexes with no backfill script
(ADR-006).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.logging import get_logger
from app.embedding.inputs import embedding_checksum, embedding_input, is_stale
from app.models.chunk import Chunk
from app.repositories.embedding import EmbeddingRepository

_logger = get_logger(__name__)


@dataclass(slots=True)
class IndexPlan:
    """What the indexer will do to a version's corpus."""

    to_embed: list[Chunk] = field(default_factory=list)
    skipped: list[Chunk] = field(default_factory=list)
    reused: list[Chunk] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.to_embed) + len(self.skipped) + len(self.reused)


class IncrementalIndexService:
    def __init__(self, embeddings: EmbeddingRepository) -> None:
        self._embeddings = embeddings

    async def plan(
        self, chunks: list[Chunk], *, model: str, version: str, document_version_id: str
    ) -> IndexPlan:
        """Partition `chunks`, applying vector reuse in place as it goes."""

        plan = IndexPlan()
        for chunk in chunks:
            if not is_stale(chunk, model=model, version=version):
                plan.skipped.append(chunk)
                _logger.debug(
                    "skipped chunk: already indexed",
                    extra={"document_version_id": document_version_id, "chunk_id": str(chunk.id)},
                )
                continue

            checksum = embedding_checksum(embedding_input(chunk))
            donor = await self._embeddings.find_reusable(
                checksum=checksum, model=model, version=version
            )
            if donor is not None and donor.id != chunk.id:
                self._embeddings.copy_embedding(chunk, donor)
                plan.reused.append(chunk)
                _logger.debug(
                    "reused embedding for identical text",
                    extra={"document_version_id": document_version_id, "chunk_id": str(chunk.id)},
                )
                continue

            plan.to_embed.append(chunk)

        if plan.reused:
            await self._embeddings.flush()

        _logger.info(
            "incremental index plan",
            extra={
                "document_version_id": document_version_id,
                "chunks_total": plan.total,
                "chunks_to_embed": len(plan.to_embed),
                "chunks_skipped": len(plan.skipped),
                "chunks_reused": len(plan.reused),
            },
        )
        return plan
