"""ChunkValidator — rejects or flags bad chunks (brief §13).

Every failure is *recorded*, never silent. The drop policy is asymmetric on
purpose:

  * prose that violates a size rule is dropped (the chunker guarantees it never
    should, so a violation means a bug, not knowledge worth keeping);
  * a TABLE or LIST that cannot be split further without severing a row or an
    item is FLAGGED but KEPT — losing an indivisible table to a token rule would
    destroy institutional knowledge, which is the exact failure this phase
    exists to prevent.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum

from app.chunking.types import PlannedChunk
from app.core.config import ChunkingSettings
from app.models.enums import ChunkType

# Types exempt from the minimum-size rule: a heading or a two-row table is
# legitimately short.
_SMALL_EXEMPT = {ChunkType.TABLE, ChunkType.HEADING, ChunkType.LIST}
# Types kept even when oversized, because splitting further would break a row.
_LARGE_TOLERANT = {ChunkType.TABLE, ChunkType.LIST}


class ValidationCode(StrEnum):
    EMPTY = "empty"
    DUPLICATE = "duplicate"
    TOO_SMALL = "too_small"
    TOO_LARGE = "too_large"
    MISSING_HIERARCHY = "missing_hierarchy"
    MISSING_CITATION = "missing_citation"


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    code: ValidationCode
    chunk_id: uuid.UUID
    detail: str
    dropped: bool


@dataclass(frozen=True, slots=True)
class ValidationResult:
    valid: list[PlannedChunk]
    issues: list[ValidationIssue]

    @property
    def dropped_count(self) -> int:
        return sum(1 for issue in self.issues if issue.dropped)


class ChunkValidator:
    def __init__(self, settings: ChunkingSettings) -> None:
        self._settings = settings

    def validate(self, chunks: list[PlannedChunk]) -> ValidationResult:
        valid: list[PlannedChunk] = []
        issues: list[ValidationIssue] = []
        seen_hashes: set[str] = set()

        for chunk in chunks:
            issue = self._first_issue(chunk, seen_hashes)
            if issue is None:
                seen_hashes.add(chunk.content_hash)
                valid.append(chunk)
                continue

            issues.append(issue)
            if not issue.dropped:
                seen_hashes.add(chunk.content_hash)
                valid.append(chunk)

        return ValidationResult(valid=valid, issues=issues)

    def _first_issue(self, chunk: PlannedChunk, seen_hashes: set[str]) -> ValidationIssue | None:
        def issue(code: ValidationCode, detail: str, *, dropped: bool) -> ValidationIssue:
            return ValidationIssue(code=code, chunk_id=chunk.id, detail=detail, dropped=dropped)

        if not chunk.content.strip():
            return issue(ValidationCode.EMPTY, "chunk has no content", dropped=True)

        if not chunk.section.section_path:
            return issue(
                ValidationCode.MISSING_HIERARCHY, "chunk has no section_path", dropped=True
            )

        if chunk.end_element < chunk.start_element:
            return issue(
                ValidationCode.MISSING_CITATION,
                "chunk has an invalid element span",
                dropped=True,
            )

        if chunk.content_hash in seen_hashes:
            return issue(
                ValidationCode.DUPLICATE, "identical content already chunked", dropped=True
            )

        if (
            chunk.char_count < self._settings.min_chunk_chars
            and chunk.chunk_type not in _SMALL_EXEMPT
        ):
            return issue(
                ValidationCode.TOO_SMALL,
                f"{chunk.char_count} chars < {self._settings.min_chunk_chars}",
                dropped=True,
            )

        tokens = chunk.token_estimate
        if tokens > self._settings.max_tokens:
            tolerant = chunk.chunk_type in _LARGE_TOLERANT
            return issue(
                ValidationCode.TOO_LARGE,
                f"{tokens} tokens > {self._settings.max_tokens}",
                dropped=not tolerant,
            )

        return None
