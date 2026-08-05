"""Citation construction (brief §11).

A pure map from a chunk (plus optional document/version enrichment) to a complete
`Citation`. Every identifier that lets a future answer point back to source lives
here; none may be dropped downstream (rule #4).
"""

from __future__ import annotations

from app.context.types import Citation
from app.models.chunk import Chunk


def build_citation(
    chunk: Chunk, *, document_title: str | None = None, version_number: int | None = None
) -> Citation:
    return Citation(
        chunk_id=str(chunk.id),
        document_id=str(chunk.document_id),
        document_version_id=str(chunk.document_version_id),
        section_path=chunk.section_path,
        section_heading=chunk.section_heading,
        heading_path=list(chunk.heading_path or []),
        page_start=chunk.page_start,
        page_end=chunk.page_end,
        document_title=document_title,
        version_number=version_number,
    )
