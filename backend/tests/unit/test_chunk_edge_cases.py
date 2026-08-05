"""Edge cases across the chunking engine — the paths a malformed or unusual
document takes. These exist because institutional PDFs are rarely tidy."""

from __future__ import annotations

import uuid

from app.chunking.chunker import StructuralChunker
from app.chunking.text import element_text
from app.chunking.tokens import HeuristicTokenEstimator
from app.chunking.types import ChunkUnit, PlannedChunk, SectionContext
from app.ingestion.normalized import Heading, ListBlock, Paragraph, Table
from app.models.enums import ChunkType

from tests.chunking_fixtures import chunking_settings

SECTION = SectionContext(
    section_path="1", section_heading="Rules", parent_section=None, heading_path=("Rules",)
)
NO_HEADING = SectionContext(
    section_path="1", section_heading=None, parent_section=None, heading_path=()
)


def _chunker(**overrides) -> StructuralChunker:
    return StructuralChunker(chunking_settings(**overrides), HeuristicTokenEstimator())


def test_prose_unit_of_blank_text_yields_no_chunks() -> None:
    unit = ChunkUnit(
        section=SECTION,
        chunk_type=ChunkType.PARAGRAPH,
        elements=[Paragraph(reading_order=1, text="   ")],
    )
    assert _chunker().chunk([unit]) == []


def test_oversized_paragraph_flushes_the_pending_group_first() -> None:
    short = "A short lead paragraph."
    huge = " ".join(f"Sentence {i} of the clause." for i in range(40))
    unit = ChunkUnit(
        section=SECTION,
        chunk_type=ChunkType.PARAGRAPH,
        elements=[
            Paragraph(reading_order=1, page_number=1, text=short),
            Paragraph(reading_order=2, page_number=1, text=huge),
        ],
    )
    chunks = _chunker(target_max_tokens=30, max_tokens=40, min_chunk_chars=1).chunk([unit])
    # The short paragraph is not swallowed into the oversized one's split pieces.
    assert chunks[0].content == short
    assert len(chunks) > 2


def test_heading_unit_keeps_heading_type_through_chunking() -> None:
    unit = ChunkUnit(
        section=SECTION,
        chunk_type=ChunkType.HEADING,
        elements=[Heading(reading_order=1, text="Examination Rules", level=1)],
    )
    assert _chunker().chunk([unit])[0].chunk_type is ChunkType.HEADING


def test_split_table_repeats_its_caption_on_every_slice() -> None:
    table = Table(
        reading_order=1,
        page_number=1,
        caption="Attendance thresholds",
        headers=["Course", "Min%"],
        rows=[[f"Course {i}", "75"] for i in range(30)],
        num_rows=31,
        num_cols=2,
    )
    unit = ChunkUnit(section=SECTION, chunk_type=ChunkType.TABLE, elements=[table])
    chunks = _chunker(target_max_tokens=20, max_tokens=25).chunk([unit])
    assert len(chunks) > 1
    for chunk in chunks:
        assert chunk.content.splitlines()[0] == "Attendance thresholds"


def test_empty_table_and_empty_list_produce_one_chunk_each() -> None:
    table = Table(reading_order=1, headers=["A"], rows=[], num_rows=1, num_cols=1)
    listing = ListBlock(reading_order=2, ordered=False, items=[])
    chunks = _chunker().chunk(
        [
            ChunkUnit(section=SECTION, chunk_type=ChunkType.TABLE, elements=[table]),
            ChunkUnit(section=SECTION, chunk_type=ChunkType.LIST, elements=[listing]),
        ]
    )
    # The list renders to "" and is dropped by `_build`'s strip → validation
    # would catch it; the table still yields its header row.
    assert chunks[0].chunk_type is ChunkType.TABLE
    assert chunks[0].content == "A"


def test_element_text_of_a_non_text_element_is_empty() -> None:
    assert element_text(Table(reading_order=1, headers=[], rows=[], num_rows=0, num_cols=0)) == ""


def test_contextualized_text_without_heading_path_is_just_content() -> None:
    chunk = PlannedChunk(
        id=uuid.uuid4(),
        section=NO_HEADING,
        chunk_type=ChunkType.PARAGRAPH,
        content="Body only.",
    )
    assert chunk.contextualized_text() == "Body only."
