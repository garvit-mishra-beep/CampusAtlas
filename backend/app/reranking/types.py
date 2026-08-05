"""Reranking domain types — the vocabulary shared across the reranker.

Free of SQLAlchemy and torch on purpose: these describe *what* reranking does,
so the calibration/dedup/diversity logic reasons about plain data while the
provider and repositories own the infrastructure details.

A `RerankCandidate` **wraps** a `RetrievalCandidate` rather than copying its
fields — the evidence (chunk, governance, citation metadata, RRF provenance) is
carried through byte-for-byte, which is how the reranker keeps its promise never
to modify evidence (brief §8, rule #4).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.models.chunk import Chunk
from app.retrieval.types import RetrievalCandidate, RetrievalRequest, RetrievalResult


@dataclass(frozen=True, slots=True)
class RerankRequest:
    """A reranking request: the underlying retrieval request plus optional
    reranking overrides. The reranker never retrieves on its own — it always
    runs Hybrid Retrieval first, then reorders (brief, Existing Pipeline)."""

    retrieval: RetrievalRequest
    top_k: int | None = None
    max_candidates: int | None = None
    min_confidence: float | None = None

    @property
    def query(self) -> str:
        return self.retrieval.query


@dataclass(frozen=True, slots=True)
class RerankConfig:
    """The fully-resolved reranking knobs for one request (request overrides
    merged over `RerankingSettings`)."""

    max_candidates: int
    top_k: int
    batch_size: int
    timeout_ms: int
    max_retries: int
    min_confidence: float
    duplicate_suppression_enabled: bool
    diversity_enabled: bool
    diversity_lambda: float


@dataclass(slots=True)
class PreparedCandidate:
    """A candidate paired with the passage text the cross-encoder will score.

    `passage` is derived, never persisted, and never mutates the chunk — it is
    the reranker's read-only view of the evidence (brief §3)."""

    candidate: RetrievalCandidate
    passage: str

    @property
    def chunk(self) -> Chunk:
        return self.candidate.chunk


@dataclass(slots=True)
class RerankCandidate:
    """A reranked candidate with full before/after provenance (brief §9).

    Every field needed to explain and audit the ranking decision is here:
    where it started (`original_rank`, `original_rrf_score`), what the model
    said (`cross_encoder_score`, `confidence`), where it ended (`final_rank`),
    and the delta (`rank_change`, `reason`).
    """

    candidate: RetrievalCandidate
    cross_encoder_score: float  # calibrated to [0, 1] — never the raw logit
    confidence: float
    original_rank: int  # the RRF final_rank this candidate arrived with
    original_rrf_score: float
    final_rank: int = 0
    rank_change: int = 0  # original_rank - final_rank; >0 promoted, <0 demoted
    reason: str = ""
    # chunk ids of duplicates this candidate absorbed (brief §6). Kept for the
    # audit trail: nothing is dropped silently.
    suppressed_duplicates: list[str] = field(default_factory=list)

    @property
    def chunk(self) -> Chunk:
        return self.candidate.chunk

    @property
    def promoted(self) -> bool:
        return self.rank_change > 0

    @property
    def demoted(self) -> bool:
        return self.rank_change < 0


@dataclass(slots=True)
class RerankTimings:
    prepare_ms: int = 0
    inference_ms: int = 0
    calibration_ms: int = 0
    dedup_ms: int = 0
    diversity_ms: int = 0
    validation_ms: int = 0
    total_ms: int = 0


@dataclass(slots=True)
class RerankResult:
    """The output of the engine: the reranked candidate set plus diagnostics.

    When `reranked` is False the candidates are the Hybrid Retrieval ordering,
    unchanged — the guaranteed fallback (brief rule #6). `fallback_reason` says
    why (disabled, model unavailable, timeout, ...).
    """

    candidates: list[RerankCandidate]
    query: str
    model: str
    reranked: bool
    fallback_reason: str | None
    timings: RerankTimings
    retrieval: RetrievalResult
    duplicates_removed: int = 0
    dropped_below_confidence: int = 0
    over_budget: bool = False

    @property
    def promotions(self) -> int:
        return sum(1 for c in self.candidates if c.promoted)

    @property
    def demotions(self) -> int:
        return sum(1 for c in self.candidates if c.demoted)
