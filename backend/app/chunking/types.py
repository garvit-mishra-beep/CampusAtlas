"""Chunking domain types — the vocabulary shared by planner, chunker, validator.

`PlannedChunk` is the in-memory chunk before persistence. It carries everything
the `chunks` table needs, so the persistence layer is a pure mapping with no
business decisions (brief §14).
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.ingestion.normalized import Element
from app.models.enums import ChunkType, LifecycleStatus


@dataclass(frozen=True, slots=True)
class SectionContext:
    """A chunk's position in the document hierarchy (brief §3, §10)."""

    section_path: str  # e.g. "2.1.3"
    section_heading: str | None
    parent_section: str | None  # parent's section_path, None at top level
    # Full ancestor chain of headings, outermost first — the heading inheritance
    # ("University Regulations → Examination Rules → Attendance → Medical Leave").
    heading_path: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ChunkGovernance:
    """Immutable governance context inherited by every chunk (brief §12).

    `lifecycle_status` is an INGEST-TIME SNAPSHOT only. Lifecycle is mutable
    (active → superseded happens after chunking), so retrieval must never filter
    on the chunk's copy — it filters by joining `document_versions`
    (docs/04 §3.2). See `ChunkRepository.list_active_for_retrieval`.
    """

    document_id: uuid.UUID
    document_version_id: uuid.UUID
    institution_id: uuid.UUID
    department: str | None
    language: str
    source_priority: int
    effective_date: datetime
    lifecycle_status_at_ingest: LifecycleStatus


@dataclass(slots=True)
class ChunkUnit:
    """A planner output: one atomic structural unit of a section, never split
    across a structural boundary (brief §2)."""

    section: SectionContext
    chunk_type: ChunkType
    elements: list[Element]


@dataclass(slots=True)
class PlannedChunk:
    """A chunk produced by the chunker, before validation/persistence."""

    id: uuid.UUID
    section: SectionContext
    chunk_type: ChunkType
    content: str
    # Structural payload for TABLE / LIST chunks so their shape survives the DB
    # round-trip — tables are never flattened away (brief §6, §7).
    structured_content: dict[str, Any] | None = None
    # Citation boundaries (brief §11): reading-order span + page span.
    start_element: int = 0
    end_element: int = 0
    page_start: int | None = None
    page_end: int | None = None
    references_section: list[str] = field(default_factory=list)
    # Computed once by the chunker (via the TokenEstimator seam).
    token_estimate: int = 0
    # Assigned after validation, in document order.
    chunk_index: int = 0
    parent_chunk_id: uuid.UUID | None = None

    @property
    def char_count(self) -> int:
        return len(self.content)

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.content.encode("utf-8")).hexdigest()

    def contextualized_text(self) -> str:
        """The text a future embedder should encode: heading path + body.

        `content` stays verbatim source text (PRD §4.2 near-verbatim), while the
        heading path makes the chunk independently correct if quoted alone
        (docs/05 §2.2). Phase 4 embeds THIS, not `content` — one contract, one
        place.
        """
        if not self.section.heading_path:
            return self.content
        header = " > ".join(self.section.heading_path)
        return f"{header}\n\n{self.content}"
