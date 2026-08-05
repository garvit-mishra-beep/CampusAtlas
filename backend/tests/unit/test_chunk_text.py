"""Chunking text utilities: classification, references, rendering (brief §5, §11)."""

from __future__ import annotations

import pytest
from app.chunking.text import (
    classify_text,
    extract_references,
    is_exception,
    is_rule,
    list_structure,
    render_list,
    render_table,
    split_sentences,
    table_structure,
)
from app.chunking.tokens import HeuristicTokenEstimator
from app.ingestion.normalized import ListBlock, ListItem, Table
from app.models.enums import ChunkType


def _table() -> Table:
    return Table(
        reading_order=1,
        page_number=2,
        headers=["Course", "Min%"],
        rows=[["Math", "75"], ["Physics", "80"]],
        num_rows=3,
        num_cols=2,
        caption="Attendance thresholds",
    )


def _list() -> ListBlock:
    return ListBlock(
        reading_order=1,
        ordered=False,
        items=[
            ListItem(text="Apply in writing", children=[ListItem(text="Attach certificate")]),
            ListItem(text="Await approval"),
        ],
    )


# --- classification ---------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Except in cases of documented medical leave.", ChunkType.EXCEPTION),
        ("Attendance means physical presence in class.", ChunkType.DEFINITION),
        ("Students shall maintain 75% attendance.", ChunkType.RULE),
        ("This circular is issued for information.", ChunkType.NOTICE),
        ("The semester begins in August.", ChunkType.PARAGRAPH),
    ],
)
def test_classify_text(text: str, expected: ChunkType) -> None:
    assert classify_text(text) is expected


def test_exception_wins_over_rule() -> None:
    # A sentence with both "shall" and "except" is an exception, not a rule —
    # otherwise a qualifier would be indexed as an absolute rule.
    text = "No relaxation shall be granted except on medical grounds."
    assert classify_text(text) is ChunkType.EXCEPTION
    assert is_exception(text) is True
    assert is_rule(text) is False


def test_appendix_detected_from_heading() -> None:
    assert classify_text("Some text.", heading="Appendix A - Forms") is ChunkType.APPENDIX


# --- references -------------------------------------------------------------


def test_extract_references_dedupes_and_orders() -> None:
    text = "As defined in Section 4.1 and Clause 2, see also section 4.1 again."
    assert extract_references(text) == ["4.1", "2"]


def test_extract_references_none() -> None:
    assert extract_references("No cross references here.") == []


# --- rendering --------------------------------------------------------------


def test_render_table_keeps_headers_and_rows() -> None:
    rendered = render_table(_table())
    assert rendered.splitlines() == [
        "Attendance thresholds",
        "Course | Min%",
        "Math | 75",
        "Physics | 80",
    ]


def test_table_structure_is_lossless() -> None:
    structure = table_structure(_table())
    assert structure["headers"] == ["Course", "Min%"]
    assert structure["rows"] == [["Math", "75"], ["Physics", "80"]]
    assert structure["type"] == "table"


def test_render_list_preserves_nesting_and_markers() -> None:
    assert render_list(_list()).splitlines() == [
        "- Apply in writing",
        "  - Attach certificate",
        "- Await approval",
    ]


def test_render_ordered_list_uses_numbers() -> None:
    block = _list().model_copy(update={"ordered": True})
    assert render_list(block).splitlines()[0] == "1. Apply in writing"


def test_list_structure_preserves_children() -> None:
    structure = list_structure(_list())
    assert structure["ordered"] is False
    assert structure["items"][0]["children"][0]["text"] == "Attach certificate"


# --- sentences / tokens -----------------------------------------------------


def test_split_sentences() -> None:
    assert split_sentences("One rule. Two rules! Three?") == ["One rule.", "Two rules!", "Three?"]


def test_split_sentences_single() -> None:
    assert split_sentences("no terminator") == ["no terminator"]


def test_token_estimator() -> None:
    estimator = HeuristicTokenEstimator()
    assert estimator.estimate("") == 0
    assert estimator.estimate("abcd") == 1
    assert estimator.estimate("a" * 401) == 101
