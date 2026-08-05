"""Quality-validation tests (brief §14)."""

from __future__ import annotations

import pytest
from app.ingestion.errors import (
    EmptyDocumentError,
    InsufficientTextError,
    MalformedStructureError,
)
from app.ingestion.normalized import (
    NormalizedDocument,
    PageInfo,
    Paragraph,
    Section,
)
from app.ingestion.quality import validate_document_quality


def _section(*paragraphs: str) -> Section:
    return Section(
        section_path="1",
        heading_text="H",
        level=1,
        elements=[
            Paragraph(reading_order=i + 1, page_number=1, text=t) for i, t in enumerate(paragraphs)
        ],
    )


def test_empty_document_rejected() -> None:
    doc = NormalizedDocument(pages=[], sections=[])
    with pytest.raises(EmptyDocumentError):
        validate_document_quality(doc, min_text_chars=32)


def test_no_text_rejected() -> None:
    doc = NormalizedDocument(sections=[Section(section_path="1", heading_text=None, level=0)])
    with pytest.raises(EmptyDocumentError):
        validate_document_quality(doc, min_text_chars=32)


def test_insufficient_text_rejected() -> None:
    doc = NormalizedDocument(sections=[_section("short")])
    with pytest.raises(InsufficientTextError):
        validate_document_quality(doc, min_text_chars=100)


def test_sufficient_text_passes() -> None:
    doc = NormalizedDocument(
        pages=[PageInfo(page_number=1)],
        sections=[_section("Students must maintain seventy-five percent attendance overall.")],
    )
    validate_document_quality(doc, min_text_chars=32)  # no raise


def test_non_monotonic_reading_order_rejected() -> None:
    section = Section(
        section_path="1",
        heading_text="H",
        level=1,
        elements=[
            Paragraph(reading_order=5, page_number=1, text="Enough text to pass the length gate."),
            Paragraph(reading_order=2, page_number=1, text="Out of order element here now."),
        ],
    )
    with pytest.raises(MalformedStructureError):
        validate_document_quality(NormalizedDocument(sections=[section]), min_text_chars=10)


def test_backwards_page_numbers_rejected() -> None:
    section = Section(
        section_path="1",
        heading_text="H",
        level=1,
        elements=[
            Paragraph(reading_order=1, page_number=3, text="Text long enough to pass gate one."),
            Paragraph(reading_order=2, page_number=1, text="Text long enough to pass gate two."),
        ],
    )
    with pytest.raises(MalformedStructureError):
        validate_document_quality(NormalizedDocument(sections=[section]), min_text_chars=10)
