"""Token counting + citation construction (brief §9, §11)."""

from __future__ import annotations

from types import SimpleNamespace

from app.context.citation import build_citation
from app.context.tokens import count_tokens


def test_count_tokens_is_positive_and_zero_for_empty() -> None:
    assert count_tokens("") == 0
    assert count_tokens("a" * 40) == 10  # ~4 chars/token


def test_build_citation_carries_every_identifier() -> None:
    chunk = SimpleNamespace(
        id="c1",
        document_id="d1",
        document_version_id="v1",
        section_path="2.1",
        section_heading="Attendance",
        heading_path=["Rules", "Attendance"],
        page_start=3,
        page_end=4,
    )
    c = build_citation(chunk, document_title="Regulations", version_number=2)  # type: ignore[arg-type]
    assert c.chunk_id == "c1"
    assert c.document_id == "d1"
    assert c.document_version_id == "v1"
    assert c.section_path == "2.1"
    assert c.document_title == "Regulations"
    assert c.version_number == 2
    assert c.is_complete()


def test_incomplete_citation_is_detected() -> None:
    chunk = SimpleNamespace(
        id="c1",
        document_id="d1",
        document_version_id="",  # missing
        section_path="2.1",
        section_heading=None,
        heading_path=[],
        page_start=None,
        page_end=None,
    )
    assert not build_citation(chunk).is_complete()  # type: ignore[arg-type]
