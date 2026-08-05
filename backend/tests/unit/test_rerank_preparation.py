"""Passage construction: title + heading + content, non-mutating (brief §3)."""

from __future__ import annotations

from types import SimpleNamespace

from app.reranking.preparation import build_passage


def _chunk(content: str, heading_path: list[str]) -> SimpleNamespace:
    return SimpleNamespace(content=content, heading_path=heading_path)


def test_passage_includes_title_heading_and_content() -> None:
    chunk = _chunk("Students must maintain 75% attendance.", ["Rules", "Attendance"])
    passage = build_passage(chunk, title="Academic Regulations")  # type: ignore[arg-type]
    assert passage == (
        "Academic Regulations\nRules > Attendance\nStudents must maintain 75% attendance."
    )


def test_passage_without_title() -> None:
    chunk = _chunk("Body text.", ["Rules"])
    assert build_passage(chunk) == "Rules\nBody text."  # type: ignore[arg-type]


def test_passage_without_heading_is_just_content() -> None:
    chunk = _chunk("Body only.", [])
    assert build_passage(chunk) == "Body only."  # type: ignore[arg-type]
