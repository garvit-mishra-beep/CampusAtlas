"""StructuralChunkingService — units → chunks, then relationships (brief §15, §10).

Two responsibilities, in order:
  1. `chunk`   — delegate boundary/size decisions to `StructuralChunker`.
  2. `finalize` — assign `chunk_index` and `parent_chunk_id`.

`finalize` runs AFTER validation, on the surviving chunks only. Assigning parents
before validation would let a dropped chunk orphan its children, silently
breaking the context-expansion graph (brief §10).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator

from app.chunking.chunker import StructuralChunker
from app.chunking.tokens import HeuristicTokenEstimator, TokenEstimator
from app.chunking.types import ChunkUnit, PlannedChunk, SectionContext
from app.core.config import ChunkingSettings


class StructuralChunkingService:
    def __init__(
        self,
        settings: ChunkingSettings,
        estimator: TokenEstimator | None = None,
    ) -> None:
        self._chunker = StructuralChunker(settings, estimator or HeuristicTokenEstimator())

    def chunk(self, units: list[ChunkUnit]) -> list[PlannedChunk]:
        return self._chunker.chunk(units)

    def finalize(self, chunks: list[PlannedChunk]) -> list[PlannedChunk]:
        """Number the chunks in document order and wire the parent–child graph.

        A section's FIRST surviving chunk is its "anchor". Continuation chunks of
        that section hang off the anchor; the anchor itself hangs off the nearest
        ancestor section that produced an anchor. The result is the
        chapter → section → clause → exception chain brief §10 asks for.
        """
        anchors: dict[str, uuid.UUID] = {}

        for index, chunk in enumerate(chunks):
            chunk.chunk_index = index
            path = chunk.section.section_path

            if path in anchors:
                # A continuation chunk of an already-anchored section.
                chunk.parent_chunk_id = anchors[path]
                continue

            anchors[path] = chunk.id
            chunk.parent_chunk_id = self._nearest_ancestor_anchor(chunk, anchors)

        return chunks

    @staticmethod
    def _nearest_ancestor_anchor(
        chunk: PlannedChunk, anchors: dict[str, uuid.UUID]
    ) -> uuid.UUID | None:
        for ancestor in _ancestor_paths(chunk.section):
            anchor = anchors.get(ancestor)
            if anchor is not None:
                return anchor
        return None


def _ancestor_paths(section: SectionContext) -> Iterator[str]:
    """Ancestor section paths, nearest first: "1.2.3" → "1.2" → "1".

    Starts from the recorded `parent_section` and then walks the dotted path, so
    it works even when an intermediate section produced no chunks of its own.
    """
    if section.parent_section:
        yield section.parent_section

    parts = section.section_path.split(".")
    for cut in range(len(parts) - 1, 0, -1):
        candidate = ".".join(parts[:cut])
        if candidate != section.parent_section:
            yield candidate
