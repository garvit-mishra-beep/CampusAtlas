"""DoclingParser mapping tests (brief §4, §6, §7, §8, §9).

Exercises the PURE `DoclingDocument → NormalizedDocument` mapping by building a
`DoclingDocument` with docling_core's builder API — no ML, no real file. Skipped
when docling_core is not installed (CI installs it via the dev extra; the full
Docling stack is only needed for the e2e parse test).
"""

from __future__ import annotations

import pytest

from tests.conftest import DOCLING_CORE_AVAILABLE

pytestmark = pytest.mark.skipif(not DOCLING_CORE_AVAILABLE, reason="docling_core not installed")


def _build_sample():
    from docling_core.types.doc import DoclingDocument
    from docling_core.types.doc.base import Size
    from docling_core.types.doc.document import TableCell, TableData
    from docling_core.types.doc.labels import DocItemLabel

    doc = DoclingDocument(name="sample")
    doc.add_page(page_no=1, size=Size(width=612, height=792))
    doc.add_title(text="Attendance Policy")
    doc.add_heading(text="1. General Rules", level=1)
    doc.add_text(label=DocItemLabel.TEXT, text="Students must maintain 75% attendance.")
    doc.add_list_item(text="First point", enumerated=False)
    doc.add_list_item(text="Second point", enumerated=False)
    sub = doc.add_heading(text="1.1 Exceptions", level=2)
    doc.add_text(label=DocItemLabel.TEXT, text="Medical leave is exempt.", parent=sub)
    data = TableData(
        num_rows=2,
        num_cols=2,
        table_cells=[
            TableCell(
                text="Course",
                start_row_offset_idx=0,
                end_row_offset_idx=1,
                start_col_offset_idx=0,
                end_col_offset_idx=1,
                column_header=True,
            ),
            TableCell(
                text="Min%",
                start_row_offset_idx=0,
                end_row_offset_idx=1,
                start_col_offset_idx=1,
                end_col_offset_idx=2,
                column_header=True,
            ),
            TableCell(
                text="Math",
                start_row_offset_idx=1,
                end_row_offset_idx=2,
                start_col_offset_idx=0,
                end_col_offset_idx=1,
            ),
            TableCell(
                text="75",
                start_row_offset_idx=1,
                end_row_offset_idx=2,
                start_col_offset_idx=1,
                end_col_offset_idx=2,
            ),
        ],
    )
    doc.add_table(data=data)
    return doc


def test_mapping_preserves_hierarchy() -> None:
    from app.ingestion.docling_parser import build_normalized_document

    nd = build_normalized_document(_build_sample())
    # Preamble (title) + "1. General Rules" (l1) + "1.1 Exceptions" (l2 nested).
    top = list(nd.sections)
    assert any(s.heading_text == "1. General Rules" for s in nd.iter_sections())
    exceptions = next(s for s in nd.iter_sections() if s.heading_text == "1.1 Exceptions")
    assert exceptions.level == 2
    # The subsection is nested, not flattened (brief §6).
    general = next(s for s in top if s.heading_text == "1. General Rules")
    assert exceptions in general.subsections


def test_mapping_extracts_table_headers_and_rows() -> None:
    from app.ingestion.docling_parser import build_normalized_document
    from app.ingestion.normalized import Table

    nd = build_normalized_document(_build_sample())
    table = next(e for e in nd.iter_elements() if isinstance(e, Table))
    assert table.headers == ["Course", "Min%"]
    assert table.rows == [["Math", "75"]]
    assert table.num_rows == 2 and table.num_cols == 2


def test_mapping_merges_list_items_and_keeps_order() -> None:
    from app.ingestion.docling_parser import build_normalized_document
    from app.ingestion.normalized import ListBlock

    nd = build_normalized_document(_build_sample())
    lists = [e for e in nd.iter_elements() if isinstance(e, ListBlock)]
    assert len(lists) == 1
    assert [i.text for i in lists[0].items] == ["First point", "Second point"]


def test_mapping_records_page_mapping() -> None:
    from app.ingestion.docling_parser import build_normalized_document

    nd = build_normalized_document(_build_sample())
    assert nd.page_count == 1
    assert all(el.page_number == 1 for el in nd.iter_elements() if el.page_number is not None)


def test_ocr_flag_is_carried() -> None:
    from app.ingestion.docling_parser import build_normalized_document

    assert build_normalized_document(_build_sample(), ocr_used=True).ocr_used is True


def test_maps_footnote_reference_and_image() -> None:
    from app.ingestion.docling_parser import build_normalized_document
    from app.ingestion.normalized import Footnote, Image, Reference
    from docling_core.types.doc import DoclingDocument
    from docling_core.types.doc.labels import DocItemLabel

    doc = DoclingDocument(name="s")
    doc.add_text(label=DocItemLabel.TEXT, text="Body paragraph.")
    doc.add_text(label=DocItemLabel.FOOTNOTE, text="A footnote.")
    doc.add_text(label=DocItemLabel.REFERENCE, text="Smith 2024.")
    doc.add_picture()

    nd = build_normalized_document(doc)
    types = {type(el) for el in nd.iter_elements()}
    assert Footnote in types
    assert Reference in types
    assert Image in types


def test_furniture_labels_are_dropped() -> None:
    from app.ingestion.docling_parser import build_normalized_document
    from docling_core.types.doc import DoclingDocument
    from docling_core.types.doc.labels import DocItemLabel

    doc = DoclingDocument(name="s")
    doc.add_text(label=DocItemLabel.PAGE_HEADER, text="Running header")
    doc.add_text(label=DocItemLabel.TEXT, text="Real body content here.")
    doc.add_text(label=DocItemLabel.PAGE_FOOTER, text="Page 1")

    nd = build_normalized_document(doc)
    texts = [el.text for el in nd.iter_elements() if hasattr(el, "text")]
    assert texts == ["Real body content here."]
