"""Cursor pagination primitive tests (pure, no DB)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from app.repositories.pagination import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    CursorKey,
    InvalidCursorError,
    clamp_limit,
)


def test_cursor_roundtrip() -> None:
    key = CursorKey(created_at=datetime(2026, 7, 9, 12, 0, tzinfo=UTC), id=uuid.uuid4())
    assert CursorKey.decode(key.encode()) == key


@pytest.mark.parametrize("token", ["not-base64!!", "", "YWJj", "%%%"])
def test_malformed_cursor_rejected(token: str) -> None:
    with pytest.raises(InvalidCursorError):
        CursorKey.decode(token)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(None, DEFAULT_PAGE_SIZE), (0, 1), (1, 1), (50, 50), (1000, MAX_PAGE_SIZE)],
)
def test_clamp_limit(value: int | None, expected: int) -> None:
    assert clamp_limit(value) == expected
