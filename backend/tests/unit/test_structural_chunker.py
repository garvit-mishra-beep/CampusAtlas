"""StructuralChunker tests — sizing, splitting, overlap, cohesion (brief §6-§9).

These are the tests that protect corpus quality: a rule must never be severed
from its exception, a table row must never be split, and a list item must never
be orphaned from its children.
"""

from __future__ import annotations

from app.chunking.chunker import StructuralChunker
from app.chunking.planner import ChunkPlanner
from app.chunking.tokens import HeuristicTokenEstimator
from app.chunking.types import ChunkUnit, SectionContext
from app.ingestion.normalized import ListBlock, ListItem, Paragraph, Table
from app.models.enums import ChunkType

from tests.chunking_fixtures import (
    EXCEPTION_TEXT,
    RULE_TEXT,
    chunking_settings,
    regulation_document,
)

SECTION = SectionContext(
    section_path="1.1",
    section_heading="Attendance",
    parent_section="1",
    heading_path=("Examination Rules", "Attendance"),
)


def _chunker(**overrides):
    return StructuralChunker(chunking_settings(**overrides), HeuristicTokenEstimator())


def _prose_unit(*texts: str, chunk_type: ChunkType = ChunkType.PARAGRAPH) -> ChunkUnit:
    elements = [Paragraph(reading_order=i + 1, page_number=1, text=t) for i, t in enumerate(texts)]
    return ChunkUnit(section=SECTION, chunk_type=chunk_type, elements=elements)


# --- happy path -------------------------------------------------------------


def test_regulation_document_chunks_end_to_end() -> None:
    units = ChunkPlanner().plan(regulation_document())
    chunks = _chunker().chunk(units)
    types = [c.chunk_type for c in chunks]
    assert ChunkType.TABLE in types
    assert ChunkType.LIST in types
    assert all(c.content.strip() for c in chunks)


def test_rule_and_its_exception_stay_in_one_chunk() -> None:
    """docs/05 §2.1: never quote a rule as absolute when the source qualifies it."""
    chunks = _chunker().chunk([_prose_unit(RULE_TEXT, EXCEPTION_TEXT)])
    assert len(chunks) == 1
    assert RULE_TEXT in chunks[0].content
    assert EXCEPTION_TEXT in chunks[0].content


def test_rule_kept_with_exception_even_past_the_soft_target() -> None:
    # Soft target forces a break, but cohesion overrides it up to the hard max.
    chunker = _chunker(target_max_tokens=10, max_tokens=1000)
    chunks = chunker.chunk([_prose_unit(RULE_TEXT, EXCEPTION_TEXT)])
    assert len(chunks) == 1


def test_rule_repeated_as_overlap_when_it_cannot_fit_with_its_exception() -> None:
    """When a preceding paragraph makes rule+exception exceed the hard max, they
    split — but the exception chunk carries its parent rule forward (brief §9)."""
    filler = "Alpha beta gamma delta epsilon zeta eta theta."
    rule = "Students must attend."
    exception = "Except on medical grounds."
    # filler+rule = 18 tokens (fits target); +exception = 25 tokens (> hard max
    # 20, so cohesion cannot save it); rule+exception alone = 13 tokens (fits).
    chunker = _chunker(target_max_tokens=18, max_tokens=20)
    chunks = chunker.chunk([_prose_unit(filler, rule, exception)])

    assert len(chunks) == 2
    assert chunks[1].content.startswith(rule)
    assert exception in chunks[1].content


def test_overlap_never_pushes_a_chunk_past_the_hard_maximum() -> None:
    intro = "The following conditions apply to every candidate without exception."
    body = "Attendance is computed monthly. " * 20
    chunker = _chunker(target_max_tokens=12, max_tokens=170)
    for chunk in chunker.chunk([_prose_unit(intro, body)]):
        assert chunk.token_estimate <= 170


def test_intro_sentence_repeated_on_continuation_chunks() -> None:
    intro = "The following conditions apply."
    body = "Attendance is computed monthly. " * 20
    chunker = _chunker(target_max_tokens=12, max_tokens=1000)
    chunks = chunker.chunk([_prose_unit(intro, body)])
    assert len(chunks) >= 2
    assert chunks[1].content.startswith(intro)


def test_intro_overlap_can_be_disabled() -> None:
    intro = "The following conditions apply."
    body = "Attendance is computed monthly."
    chunker = _chunker(target_max_tokens=5, max_tokens=1000, intro_overlap=False, min_chunk_chars=1)
    chunks = chunker.chunk([_prose_unit(intro, body)])
    assert len(chunks) == 2
    assert not chunks[1].content.startswith(intro)


# --- oversized units --------------------------------------------------------


def test_oversized_paragraph_splits_only_at_sentence_boundaries() -> None:
    sentences = [f"Rule number {i} applies to all students." for i in range(30)]
    chunker = _chunker(target_max_tokens=30, max_tokens=40)
    chunks = chunker.chunk([_prose_unit(" ".join(sentences))])
    assert len(chunks) > 1
    # Every chunk ends on a complete sentence — nothing was cut mid-sentence.
    for chunk in chunks:
        assert chunk.content.rstrip().endswith(".")


def test_no_prose_chunk_exceeds_the_hard_maximum() -> None:
    sentences = [f"Clause {i} states an obligation for candidates." for i in range(60)]
    chunker = _chunker(target_max_tokens=30, max_tokens=40)
    for chunk in chunker.chunk([_prose_unit(" ".join(sentences))]):
        assert chunk.token_estimate <= 40


def test_tiny_trailing_chunk_is_merged_not_lost() -> None:
    # target_max=8 forces "tiny" into its own group; min_chunk_chars=60 makes it
    # a sliver that validation would drop — so it is folded back instead.
    chunker = _chunker(target_max_tokens=8, max_tokens=1000, min_chunk_chars=60)
    chunks = chunker.chunk([_prose_unit("A" * 40 + ".", "tiny")])
    assert len(chunks) == 1
    assert "tiny" in chunks[0].content


# --- tables -----------------------------------------------------------------


def _table_unit(rows: list[list[str]]) -> ChunkUnit:
    table = Table(
        reading_order=5,
        page_number=2,
        headers=["Course", "Min%"],
        rows=rows,
        num_rows=len(rows) + 1,
        num_cols=2,
    )
    return ChunkUnit(section=SECTION, chunk_type=ChunkType.TABLE, elements=[table])


def test_small_table_is_a_single_table_chunk_with_structure() -> None:
    chunks = _chunker().chunk([_table_unit([["Math", "75"]])])
    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.chunk_type is ChunkType.TABLE
    assert chunk.structured_content["headers"] == ["Course", "Min%"]
    assert chunk.structured_content["rows"] == [["Math", "75"]]


def test_large_table_splits_between_rows_repeating_headers() -> None:
    rows = [[f"Course {i}", "75"] for i in range(40)]
    chunker = _chunker(target_max_tokens=20, max_tokens=25)
    chunks = chunker.chunk([_table_unit(rows)])

    assert len(chunks) > 1
    seen_rows: list[list[str]] = []
    for chunk in chunks:
        assert chunk.chunk_type is ChunkType.TABLE
        # Header repeated so each table chunk stands alone.
        assert chunk.content.splitlines()[0] == "Course | Min%"
        seen_rows.extend(chunk.structured_content["rows"])
    # No row lost, no row split.
    assert seen_rows == rows


# --- lists ------------------------------------------------------------------


def _list_unit(items: list[ListItem], *, ordered: bool = False) -> ChunkUnit:
    block = ListBlock(reading_order=6, page_number=3, ordered=ordered, items=items)
    return ChunkUnit(section=SECTION, chunk_type=ChunkType.LIST, elements=[block])


def test_small_list_is_a_single_list_chunk_preserving_nesting() -> None:
    items = [ListItem(text="Parent", children=[ListItem(text="Child")])]
    chunk = _chunker().chunk([_list_unit(items)])[0]
    assert chunk.chunk_type is ChunkType.LIST
    assert chunk.structured_content["items"][0]["children"][0]["text"] == "Child"
    assert "  - Child" in chunk.content


def test_large_list_splits_between_top_level_items_keeping_children() -> None:
    items = [
        ListItem(text=f"Requirement number {i}", children=[ListItem(text=f"Detail {i}")])
        for i in range(20)
    ]
    chunker = _chunker(target_max_tokens=20, max_tokens=25)
    chunks = chunker.chunk([_list_unit(items)])

    assert len(chunks) > 1
    seen: list[str] = []
    for chunk in chunks:
        for item in chunk.structured_content["items"]:
            seen.append(item["text"])
            # A child is never orphaned from its parent item.
            assert item["children"][0]["text"] == f"Detail {item['text'].split()[-1]}"
    assert seen == [item.text for item in items]


# --- citation integrity ------------------------------------------------------


def test_chunk_records_element_span_and_page_range() -> None:
    unit = ChunkUnit(
        section=SECTION,
        chunk_type=ChunkType.PARAGRAPH,
        elements=[
            Paragraph(reading_order=3, page_number=2, text="First paragraph of the clause."),
            Paragraph(reading_order=4, page_number=3, text="Second paragraph of the clause."),
        ],
    )
    chunk = _chunker().chunk([unit])[0]
    assert (chunk.start_element, chunk.end_element) == (3, 4)
    assert (chunk.page_start, chunk.page_end) == (2, 3)


def test_references_extracted_into_metadata() -> None:
    chunk = _chunker().chunk([_prose_unit(RULE_TEXT)])[0]
    assert chunk.references_section == ["4.1"]


def test_contextualized_text_prepends_heading_path() -> None:
    chunk = _chunker().chunk([_prose_unit(RULE_TEXT)])[0]
    assert chunk.contextualized_text().startswith("Examination Rules > Attendance")
    # `content` itself stays verbatim (PRD §4.2 near-verbatim).
    assert chunk.content == RULE_TEXT


def test_content_hash_is_stable_and_content_derived() -> None:
    chunks = _chunker().chunk([_prose_unit(RULE_TEXT)])
    again = _chunker().chunk([_prose_unit(RULE_TEXT)])
    assert chunks[0].content_hash == again[0].content_hash
    assert len(chunks[0].content_hash) == 64
