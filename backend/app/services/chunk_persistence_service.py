"""ChunkPersistenceService — maps PlannedChunk → Chunk and stores it (brief §15).

Re-chunking replaces a version's corpus wholesale: chunks are derived data, so
the old set is deleted and the new set written in the same transaction. Every
chunk inherits its governance context (brief §12) — none is ever written
without one.
"""

from __future__ import annotations

from app.chunking.types import ChunkGovernance, PlannedChunk
from app.models.chunk import Chunk
from app.repositories.chunk import ChunkRepository


class ChunkPersistenceService:
    def __init__(self, chunks: ChunkRepository) -> None:
        self._chunks = chunks

    async def replace(
        self, *, governance: ChunkGovernance, planned: list[PlannedChunk]
    ) -> list[Chunk]:
        await self._chunks.delete_for_version(governance.document_version_id)
        rows = [self._to_model(chunk, governance) for chunk in planned]
        await self._chunks.add_all(rows)
        return rows

    @staticmethod
    def _to_model(chunk: PlannedChunk, governance: ChunkGovernance) -> Chunk:
        return Chunk(
            id=chunk.id,
            document_id=governance.document_id,
            document_version_id=governance.document_version_id,
            chunk_index=chunk.chunk_index,
            parent_chunk_id=chunk.parent_chunk_id,
            section_path=chunk.section.section_path,
            section_heading=chunk.section.section_heading,
            parent_section=chunk.section.parent_section,
            heading_path=list(chunk.section.heading_path),
            chunk_type=chunk.chunk_type,
            content=chunk.content,
            structured_content=chunk.structured_content,
            start_element=chunk.start_element,
            end_element=chunk.end_element,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            references_section=list(chunk.references_section),
            institution_id=governance.institution_id,
            department=governance.department,
            language=governance.language,
            source_priority=governance.source_priority,
            effective_date=governance.effective_date,
            lifecycle_status_at_ingest=governance.lifecycle_status_at_ingest,
            char_count=chunk.char_count,
            token_estimate=chunk.token_estimate,
            content_hash=chunk.content_hash,
        )
