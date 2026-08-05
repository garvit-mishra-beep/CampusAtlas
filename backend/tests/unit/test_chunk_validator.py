"""ChunkValidator tests — every rule in brief §13, and the drop policy."""

from __future__ import annotations

import uuid

from app.chunking.types import PlannedChunk, SectionContext
from app.chunking.validator import ChunkValidator, ValidationCode
from app.models.enums import ChunkType

from tests.chunking_fixtures import chunking_settings

SECTION = SectionContext(
    section_path="1.1",
    section_heading="Attendance",
    parent_section="1",
    heading_path=("Rules", "Attendance"),
)


def _chunk(
    content: str = "A sufficiently long chunk of institutional text.",
    *,
    chunk_type: ChunkType = ChunkType.PARAGRAPH,
    section: SectionContext = SECTION,
    start: int = 1,
    end: int = 2,
    tokens: int = 12,
) -> PlannedChunk:
    return PlannedChunk(
        id=uuid.uuid4(),
        section=section,
        chunk_type=chunk_type,
        content=content,
        start_element=start,
        end_element=end,
        token_estimate=tokens,
    )


def _validate(*chunks: PlannedChunk, **overrides):
    return ChunkValidator(chunking_settings(**overrides)).validate(list(chunks))


def test_valid_chunk_passes_clean() -> None:
    result = _validate(_chunk())
    assert len(result.valid) == 1
    assert result.issues == []


def test_empty_chunk_dropped() -> None:
    result = _validate(_chunk(content="   "))
    assert result.valid == []
    assert result.issues[0].code is ValidationCode.EMPTY
    assert result.issues[0].dropped is True


def test_missing_hierarchy_dropped() -> None:
    orphan = SectionContext(
        section_path="", section_heading=None, parent_section=None, heading_path=()
    )
    result = _validate(_chunk(section=orphan))
    assert result.valid == []
    assert result.issues[0].code is ValidationCode.MISSING_HIERARCHY


def test_invalid_citation_span_dropped() -> None:
    result = _validate(_chunk(start=5, end=2))
    assert result.valid == []
    assert result.issues[0].code is ValidationCode.MISSING_CITATION


def test_duplicate_content_dropped() -> None:
    result = _validate(_chunk(), _chunk())
    assert len(result.valid) == 1
    assert result.issues[0].code is ValidationCode.DUPLICATE


def test_too_small_prose_dropped() -> None:
    result = _validate(_chunk(content="tiny"), min_chunk_chars=32)
    assert result.valid == []
    assert result.issues[0].code is ValidationCode.TOO_SMALL


def test_short_table_and_heading_are_exempt_from_minimum_size() -> None:
    result = _validate(
        _chunk(content="A | B", chunk_type=ChunkType.TABLE),
        _chunk(content="Rules", chunk_type=ChunkType.HEADING),
        min_chunk_chars=32,
    )
    assert len(result.valid) == 2
    assert result.issues == []


def test_oversized_prose_dropped() -> None:
    result = _validate(_chunk(tokens=5_000), max_tokens=1_000)
    assert result.valid == []
    assert result.issues[0].code is ValidationCode.TOO_LARGE
    assert result.issues[0].dropped is True


def test_oversized_table_flagged_but_kept() -> None:
    """An indivisible table must not be lost to a token rule — flag, don't drop."""
    result = _validate(_chunk(tokens=5_000, chunk_type=ChunkType.TABLE), max_tokens=1_000)
    assert len(result.valid) == 1
    assert result.issues[0].code is ValidationCode.TOO_LARGE
    assert result.issues[0].dropped is False
    assert result.dropped_count == 0


def test_dropped_count_counts_only_drops() -> None:
    result = _validate(
        _chunk(content=""),  # dropped
        _chunk(tokens=5_000, chunk_type=ChunkType.LIST),  # flagged, kept
        max_tokens=1_000,
    )
    assert result.dropped_count == 1
    assert len(result.issues) == 2
