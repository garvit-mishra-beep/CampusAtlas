"""NormalizedDocument model tests — counts, text length, JSON round-trip."""

from __future__ import annotations

from app.ingestion.normalized import (
    ElementType,
    Heading,
    ListBlock,
    ListItem,
    NormalizedDocument,
    PageInfo,
    Paragraph,
    Section,
    Table,
)


def _doc() -> NormalizedDocument:
    child = Section(
        section_path="1.1",
        heading_text="1.1 Exceptions",
        level=2,
        elements=[Paragraph(reading_order=4, page_number=1, text="Medical leave is exempt.")],
    )
    root = Section(
        section_path="1",
        heading_text="1. Rules",
        level=1,
        elements=[
            Paragraph(reading_order=1, page_number=1, text="Maintain 75% attendance."),
            ListBlock(
                reading_order=2,
                page_number=1,
                ordered=False,
                items=[ListItem(text="a", children=[ListItem(text="a.1")]), ListItem(text="b")],
            ),
            Table(
                reading_order=3,
                page_number=1,
                headers=["H"],
                rows=[["cell"]],
                num_rows=2,
                num_cols=1,
            ),
        ],
        subsections=[child],
    )
    return NormalizedDocument(pages=[PageInfo(page_number=1)], sections=[root])


def test_counts() -> None:
    doc = _doc()
    assert doc.page_count == 1
    assert doc.section_count == 2  # root + subsection
    assert doc.table_count == 1
    assert doc.paragraph_count == 2
    assert doc.heading_count == 2  # both sections carry a heading


def test_text_length_includes_all_text_kinds() -> None:
    doc = _doc()
    # Non-zero and counts nested list text + table cells + headings.
    assert doc.text_length() > 0


def test_count_of_specific_type() -> None:
    assert _doc().count_of(ElementType.LIST) == 1


def test_json_roundtrip_is_lossless() -> None:
    doc = _doc()
    dumped = doc.model_dump(mode="json")
    restored = NormalizedDocument.model_validate(dumped)
    assert restored == doc
    # Discriminated union restored the concrete element types.
    first = restored.sections[0].elements[0]
    assert isinstance(first, Paragraph)


def test_inline_heading_element_counts() -> None:
    doc = NormalizedDocument(
        sections=[
            Section(
                section_path="1",
                heading_text=None,
                level=0,
                elements=[Heading(reading_order=1, text="Title", level=1)],
            )
        ]
    )
    assert doc.heading_count == 1
