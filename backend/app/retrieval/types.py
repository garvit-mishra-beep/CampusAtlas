"""Retrieval domain types — the vocabulary shared across the pipeline.

Deliberately free of SQLAlchemy and pgvector: these describe *what* retrieval
does, so services and the RRF/validation logic reason about plain data while
repositories own the storage details.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from app.models.chunk import Chunk
from app.models.enums import SourceType


class RetrievalLeg(StrEnum):
    DENSE = "dense"
    SPARSE = "sparse"


@dataclass(frozen=True, slots=True)
class MetadataFilter:
    """Composable, optional metadata predicates (brief §5).

    Every field is optional and ANDed together. `academic_year` and `campus`
    are reserved: they are not modelled in docs/04 yet, so they are accepted but
    ignored (a documented no-op) until a future schema phase adds them — better
    an explicit reservation than an invented column.
    """

    department: str | None = None
    document_type: SourceType | None = None
    language: str | None = None
    source_priority: int | None = None
    academic_year: str | None = None  # reserved — no schema yet
    campus: str | None = None  # reserved — no schema yet

    def modelled_fields(self) -> dict[str, object]:
        """The subset of filters that map to real columns (for explainability)."""
        applied: dict[str, object] = {}
        if self.department is not None:
            applied["department"] = self.department
        if self.document_type is not None:
            applied["document_type"] = self.document_type.value
        if self.language is not None:
            applied["language"] = self.language
        if self.source_priority is not None:
            applied["source_priority"] = self.source_priority
        return applied

    def reserved_fields(self) -> list[str]:
        reserved = []
        if self.academic_year is not None:
            reserved.append("academic_year")
        if self.campus is not None:
            reserved.append("campus")
        return reserved


@dataclass(frozen=True, slots=True)
class RetrievalRequest:
    """A retrieval request. `institution_id` is mandatory — governance isolation
    (brief §4) has no default and no bypass."""

    query: str
    institution_id: uuid.UUID
    filters: MetadataFilter = field(default_factory=MetadataFilter)
    # None → fall back to configured defaults.
    dense_top_k: int | None = None
    sparse_top_k: int | None = None
    rrf_k: int | None = None
    candidate_limit: int | None = None  # size of the returned candidate set
    similarity_threshold: float | None = None
    # "Now" for effective-date governance; injectable for determinism in tests.
    as_of: datetime | None = None


@dataclass(frozen=True, slots=True)
class RetrievalFilterSpec:
    """The fully-resolved filter a retriever applies IN-QUERY.

    Combines the mandatory governance predicate (active version + institution +
    effective date, docs/04 §3.2) with the optional metadata predicate. A
    retriever cannot run without one, so governance can never be omitted.
    """

    institution_id: uuid.UUID
    as_of: datetime
    metadata: MetadataFilter


@dataclass(frozen=True, slots=True)
class Hit:
    """One chunk returned by a single retrieval leg, with its score and rank."""

    chunk: Chunk
    score: float
    rank: int  # 1-indexed within this leg
    leg: RetrievalLeg


@dataclass(frozen=True, slots=True)
class GovernanceDecision:
    """Why a candidate is allowed to be retrieved (explainability, brief §8)."""

    active: bool
    institution_id: uuid.UUID
    effective_date: datetime
    lifecycle_status: str  # LIVE status from document_versions, not the snapshot
    reason: str


@dataclass(slots=True)
class RetrievalCandidate:
    """A fused, validated candidate with full retrieval provenance (brief §8)."""

    chunk: Chunk
    rrf_score: float
    final_rank: int
    dense_rank: int | None = None
    dense_score: float | None = None
    sparse_rank: int | None = None
    sparse_score: float | None = None
    governance: GovernanceDecision | None = None
    filters_applied: dict[str, object] = field(default_factory=dict)
    reason: str = ""

    @property
    def source_legs(self) -> list[str]:
        legs = []
        if self.dense_rank is not None:
            legs.append("dense")
        if self.sparse_rank is not None:
            legs.append("sparse")
        return legs


@dataclass(frozen=True, slots=True)
class LegOutcome:
    """Per-leg diagnostics for the debug endpoint / degradation handling."""

    leg: RetrievalLeg
    succeeded: bool
    hit_count: int
    duration_ms: int
    error: str | None = None


@dataclass(slots=True)
class RetrievalResult:
    """The output of the engine: the ranked candidate set plus diagnostics."""

    candidates: list[RetrievalCandidate]
    dense: LegOutcome
    sparse: LegOutcome
    total_duration_ms: int
    fusion_duration_ms: int
    validation_duration_ms: int
    dropped_count: int
    degraded: bool
    cache_hit: bool
    query: str
    reserved_filters_ignored: list[str] = field(default_factory=list)
    # Per-leg diagnostics for the debug endpoint (chunk_id, score, rank).
    dense_debug: list[tuple[str, float, int]] = field(default_factory=list)
    sparse_debug: list[tuple[str, float, int]] = field(default_factory=list)
    dropped_debug: list[tuple[str, str]] = field(default_factory=list)
    query_plan: Any | None = None

