"""Cursor-based pagination primitives (docs/02_TRD.md §6: cursor, not offset).

Keyset pagination over `(created_at, id)` — stable under concurrent inserts,
unlike offset pagination. The cursor is an opaque base64 token; callers treat it
as a blob.
"""

from __future__ import annotations

import base64
import binascii
import json
import uuid
from dataclasses import dataclass
from datetime import datetime

from app.core.exceptions import AppError

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100


class InvalidCursorError(AppError):
    code = "invalid_cursor"
    status_code = 400


@dataclass(frozen=True, slots=True)
class CursorKey:
    """The keyset position encoded in a cursor."""

    created_at: datetime
    id: uuid.UUID

    def encode(self) -> str:
        payload = json.dumps({"c": self.created_at.isoformat(), "i": str(self.id)})
        return base64.urlsafe_b64encode(payload.encode()).decode()

    @classmethod
    def decode(cls, token: str) -> CursorKey:
        try:
            raw = base64.urlsafe_b64decode(token.encode())
            data = json.loads(raw)
            return cls(created_at=datetime.fromisoformat(data["c"]), id=uuid.UUID(data["i"]))
        except (binascii.Error, ValueError, KeyError, TypeError) as exc:
            raise InvalidCursorError("Malformed pagination cursor.") from exc


@dataclass(frozen=True, slots=True)
class Page[T]:
    """A page of results plus the cursor to fetch the next page (None if last)."""

    items: list[T]
    next_cursor: str | None


def clamp_limit(limit: int | None) -> int:
    if limit is None:
        return DEFAULT_PAGE_SIZE
    return max(1, min(limit, MAX_PAGE_SIZE))
