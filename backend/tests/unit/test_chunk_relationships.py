"""Parent–child wiring and chunk ordering (brief §10)."""

from __future__ import annotations

import uuid

from app.chunking.types import PlannedChunk, SectionContext
from app.models.enums import ChunkType
from app.services.chunk_planning_service import ChunkPlanningService
from app.services.structural_chunking_service import StructuralChunkingService

from tests.chunking_fixtures import chunking_settings, regulation_document


def _section(path: str, parent: str | None) -> SectionContext:
    return SectionContext(
        section_path=path,
        section_heading=f"H{path}",
        parent_section=parent,
        heading_path=tuple(path.split(".")),
    )


def _chunk(section: SectionContext) -> PlannedChunk:
    return PlannedChunk(
        id=uuid.uuid4(),
        section=section,
        chunk_type=ChunkType.PARAGRAPH,
        content="Institutional content of sufficient length.",
        start_element=1,
        end_element=1,
        token_estimate=10,
    )


def _service() -> StructuralChunkingService:
    return StructuralChunkingService(chunking_settings())


def test_chunk_index_is_document_order() -> None:
    chunks = [_chunk(_section("1", None)), _chunk(_section("1.1", "1"))]
    finalized = _service().finalize(chunks)
    assert [c.chunk_index for c in finalized] == [0, 1]


def test_section_anchor_parents_to_ancestor_anchor() -> None:
    chapter = _chunk(_section("1", None))
    clause = _chunk(_section("1.1", "1"))
    finalized = _service().finalize([chapter, clause])
    assert finalized[0].parent_chunk_id is None
    assert finalized[1].parent_chunk_id == chapter.id


def test_continuation_chunks_hang_off_their_section_anchor() -> None:
    anchor = _chunk(_section("1.1", "1"))
    continuation = _chunk(_section("1.1", "1"))
    continuation.content = "A different body of institutional text here."
    finalized = _service().finalize([anchor, continuation])
    assert finalized[0].parent_chunk_id is None  # no ancestor produced a chunk
    assert finalized[1].parent_chunk_id == anchor.id


def test_parent_resolves_through_a_section_that_produced_no_chunks() -> None:
    """ "1.2" has no chunk of its own; "1.2.1" must still reach "1"."""
    chapter = _chunk(_section("1", None))
    grandchild = _chunk(_section("1.2.1", "1.2"))
    finalized = _service().finalize([chapter, grandchild])
    assert finalized[1].parent_chunk_id == chapter.id


def test_top_level_chunk_has_no_parent() -> None:
    finalized = _service().finalize([_chunk(_section("1", None))])
    assert finalized[0].parent_chunk_id is None


def test_end_to_end_chain_chapter_section_clause() -> None:
    service = _service()
    units = ChunkPlanningService().plan(regulation_document())
    finalized = service.finalize(service.chunk(units))

    by_path = {}
    for chunk in finalized:
        by_path.setdefault(chunk.section.section_path, chunk)

    exams = by_path["1"]
    attendance = by_path["1.1"]
    assert exams.parent_chunk_id is None
    assert attendance.parent_chunk_id == exams.id
    # The table/list chunks of 1.1 hang off the 1.1 anchor.
    followers = [c for c in finalized if c.section.section_path == "1.1" and c is not attendance]
    assert followers and all(c.parent_chunk_id == attendance.id for c in followers)
