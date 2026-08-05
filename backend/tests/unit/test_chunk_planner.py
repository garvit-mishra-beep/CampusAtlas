"""ChunkPlanner tests — structural boundary discovery (brief §2, §3)."""

from __future__ import annotations

from app.chunking.planner import ChunkPlanner
from app.ingestion.normalized import (
    Heading,
    Image,
    NormalizedDocument,
    Paragraph,
    Section,
)
from app.models.enums import ChunkType

from tests.chunking_fixtures import regulation_document


def _plan(document: NormalizedDocument):
    return ChunkPlanner().plan(document)


def test_structural_units_are_separated_by_kind() -> None:
    units = _plan(regulation_document())
    assert [(u.section.section_path, u.chunk_type) for u in units] == [
        ("1", ChunkType.PARAGRAPH),
        ("1.1", ChunkType.EXCEPTION),  # rule + exception prose run
        ("1.1", ChunkType.TABLE),
        ("1.1", ChunkType.LIST),
    ]


def test_table_and_list_are_never_merged_into_prose() -> None:
    units = _plan(regulation_document())
    table_unit = next(u for u in units if u.chunk_type is ChunkType.TABLE)
    list_unit = next(u for u in units if u.chunk_type is ChunkType.LIST)
    assert len(table_unit.elements) == 1
    assert len(list_unit.elements) == 1


def test_heading_inheritance_builds_full_ancestor_chain() -> None:
    units = _plan(regulation_document())
    top = units[0].section
    nested = units[1].section
    assert top.heading_path == ("Examination Rules",)
    assert nested.heading_path == ("Examination Rules", "Attendance")
    assert nested.parent_section == "1"
    assert top.parent_section is None


def test_images_never_become_chunks() -> None:
    document = NormalizedDocument(
        sections=[
            Section(
                section_path="1",
                heading_text="H",
                level=1,
                elements=[
                    Image(reading_order=1, page_number=1, caption="A seal"),
                    Paragraph(reading_order=2, page_number=1, text="Real content."),
                ],
            )
        ]
    )
    units = _plan(document)
    assert len(units) == 1
    assert all(not isinstance(el, Image) for u in units for el in u.elements)


def test_heading_only_run_is_typed_as_heading() -> None:
    document = NormalizedDocument(
        sections=[
            Section(
                section_path="1",
                heading_text=None,
                level=0,
                elements=[Heading(reading_order=1, text="Attendance Policy", level=1)],
            )
        ]
    )
    assert _plan(document)[0].chunk_type is ChunkType.HEADING


def test_prose_run_breaks_and_resumes_around_a_table() -> None:
    from app.ingestion.normalized import Table

    document = NormalizedDocument(
        sections=[
            Section(
                section_path="1",
                heading_text="H",
                level=1,
                elements=[
                    Paragraph(reading_order=1, page_number=1, text="Before the table."),
                    Table(
                        reading_order=2,
                        page_number=1,
                        headers=["a"],
                        rows=[["b"]],
                        num_rows=2,
                        num_cols=1,
                    ),
                    Paragraph(reading_order=3, page_number=1, text="After the table."),
                ],
            )
        ]
    )
    assert [u.chunk_type for u in _plan(document)] == [
        ChunkType.PARAGRAPH,
        ChunkType.TABLE,
        ChunkType.PARAGRAPH,
    ]


def test_empty_document_plans_nothing() -> None:
    assert _plan(NormalizedDocument()) == []
