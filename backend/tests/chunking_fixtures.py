"""Builders for chunking tests: a small but realistic institutional document."""

from __future__ import annotations

from app.core.config import ChunkingSettings, get_settings
from app.ingestion.normalized import (
    ListBlock,
    ListItem,
    NormalizedDocument,
    PageInfo,
    Paragraph,
    Section,
    Table,
)

RULE_TEXT = "Students must maintain 75% attendance in every course as defined in Section 4.1."
EXCEPTION_TEXT = "Except in cases of documented medical leave, no relaxation shall be granted."


def chunking_settings(**overrides: object) -> ChunkingSettings:
    """Real defaults, selectively overridden (no env juggling)."""
    return get_settings().chunking.model_copy(update=overrides)


def attendance_section() -> Section:
    return Section(
        section_path="1.1",
        heading_text="Attendance",
        level=2,
        elements=[
            Paragraph(reading_order=3, page_number=2, text=RULE_TEXT),
            Paragraph(reading_order=4, page_number=2, text=EXCEPTION_TEXT),
            Table(
                reading_order=5,
                page_number=2,
                headers=["Course", "Min%"],
                rows=[["Math", "75"], ["Physics", "80"]],
                num_rows=3,
                num_cols=2,
            ),
            ListBlock(
                reading_order=6,
                page_number=3,
                ordered=True,
                items=[
                    ListItem(
                        text="Apply within seven days",
                        children=[ListItem(text="Attach a medical certificate")],
                    ),
                    ListItem(text="Await approval from the Registrar"),
                ],
            ),
        ],
    )


def regulation_document() -> NormalizedDocument:
    """Examination Rules → Attendance (with a rule, its exception, a table, a list)."""
    exams = Section(
        section_path="1",
        heading_text="Examination Rules",
        level=1,
        elements=[
            Paragraph(
                reading_order=2,
                page_number=1,
                text="These rules govern all examinations conducted by the university.",
            )
        ],
        subsections=[attendance_section()],
    )
    return NormalizedDocument(pages=[PageInfo(page_number=1)], sections=[exams])
