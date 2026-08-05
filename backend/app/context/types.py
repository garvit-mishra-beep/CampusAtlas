"""Context Assembly domain types.

Free of SQLAlchemy and any LLM concern. An `EvidenceBlock` **wraps** a `Chunk`
rather than copying its text: the chunk is the evidence, carried through
unmodified (rules #1–#3). A block's `text` is either the chunk's verbatim content
or a deterministic re-rendering of its verbatim `structured_content` (for a
reconstructed table/list) — never a rewrite.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import StrEnum

from app.models.chunk import Chunk
from app.models.enums import ChunkType
from app.reranking.types import RerankRequest, RerankResult


class BlockOrigin(StrEnum):
    RETRIEVED = "retrieved"
    EXPANDED_PARENT = "expanded_parent"
    EXPANDED_CHILD = "expanded_child"


class OrderingStrategy(StrEnum):
    RERANK = "rerank"  # by cross-encoder rank, groups kept contiguous
    DOCUMENT = "document"  # by document then section order


@dataclass(frozen=True, slots=True)
class Citation:
    """A complete, immutable pointer back to source evidence (brief §11).

    Every field the future answer needs to cite a claim. `document_title` and
    `version_number` are enrichment loaded from the document/version rows; the
    rest come straight off the chunk.
    """

    chunk_id: str
    document_id: str
    document_version_id: str
    section_path: str
    section_heading: str | None
    heading_path: list[str]
    page_start: int | None
    page_end: int | None
    document_title: str | None = None
    version_number: int | None = None

    def is_complete(self) -> bool:
        """The identifiers that must never be lost (brief §11, rule #4)."""
        return bool(
            self.chunk_id and self.document_id and self.document_version_id and self.section_path
        )


@dataclass(slots=True)
class EvidenceBlock:
    """One unit of assembled context — a chunk plus its assembly provenance."""

    chunk: Chunk
    citations: list[Citation]  # >= 1; citations[0] is primary
    role: ChunkType
    rerank_rank: int
    cross_encoder_score: float
    token_count: int
    origin: BlockOrigin = BlockOrigin.RETRIEVED
    # Rule–exception or reconstructed-structure grouping: blocks sharing a
    # group_id are kept together and dropped together (brief §4, §6).
    group_id: int | None = None
    merged_chunk_ids: list[str] = field(default_factory=list)
    # Set only for reconstructed tables/lists or merged blocks; else `text`
    # falls back to the chunk's verbatim content.
    rendered_text: str | None = None

    @property
    def text(self) -> str:
        return self.rendered_text if self.rendered_text is not None else self.chunk.content

    @property
    def chunk_id(self) -> uuid.UUID:
        return self.chunk.id

    @property
    def citation(self) -> Citation:
        return self.citations[0]

    @property
    def is_expanded(self) -> bool:
        return self.origin is not BlockOrigin.RETRIEVED


@dataclass(slots=True)
class ValidatedEvidence:
    """A governed chunk that passed evidence validation, with its rank/score and
    origin — the intermediate between reranked candidates and `EvidenceBlock`s
    (built once citations/tokens are known)."""

    chunk: Chunk
    rerank_rank: int
    cross_encoder_score: float
    origin: BlockOrigin = BlockOrigin.RETRIEVED


@dataclass(frozen=True, slots=True)
class AssemblyDecision:
    """One auditable assembly decision (brief §13)."""

    stage: str  # validation | expansion | reconstruction | dedup | compression | budget | ordering
    action: str
    detail: str
    chunk_id: str | None = None


@dataclass(frozen=True, slots=True)
class ContextConfig:
    """Fully-resolved assembly knobs for one request."""

    max_tokens: int
    expansion_enabled: bool
    expansion_depth: int
    max_parent_expansion: int
    max_child_expansion: int
    dedup_enabled: bool
    compression_enabled: bool
    merge_adjacent: bool
    max_tables: int
    max_lists: int
    ordering_strategy: OrderingStrategy


@dataclass(frozen=True, slots=True)
class ContextRequest:
    """A context-assembly request: the reranking request plus assembly overrides.
    Assembly always runs the full retrieval → rerank pipeline first, then builds
    the package (brief, Existing Pipeline)."""

    rerank: RerankRequest
    token_budget: int | None = None
    ordering_strategy: str | None = None

    @property
    def query(self) -> str:
        return self.rerank.query


@dataclass(slots=True)
class AssemblyTimings:
    validation_ms: int = 0
    expansion_ms: int = 0
    reconstruction_ms: int = 0
    dedup_ms: int = 0
    compression_ms: int = 0
    budget_ms: int = 0
    ordering_ms: int = 0
    total_ms: int = 0


@dataclass(slots=True)
class ContextPackage:
    """The final evidence package — the ONLY input Phase 8 accepts (rule #10).

    Deterministic and reproducible: the same request against the same corpus
    yields the same package. `sufficient` is False when there is no evidence to
    assemble (Phase 8 short-circuits to "not found"); a package that cannot be
    validly assembled raises instead of shipping incomplete evidence (brief §22).
    """

    query: str
    blocks: list[EvidenceBlock]
    token_count: int
    token_budget: int
    confidence: float
    sufficient: bool
    trace: list[AssemblyDecision]
    timings: AssemblyTimings
    rerank: RerankResult
    retrieved_count: int = 0
    expanded_count: int = 0
    removed_count: int = 0
    compressed_count: int = 0
    tables_reconstructed: int = 0
    lists_reconstructed: int = 0
    dropped_over_budget: int = 0
    over_budget: bool = False

    @property
    def budget_utilization(self) -> float:
        return (self.token_count / self.token_budget) if self.token_budget else 0.0

    @property
    def citations(self) -> list[Citation]:
        out: list[Citation] = []
        for block in self.blocks:
            out.extend(block.citations)
        return out

    @property
    def citation_coverage(self) -> float:
        """Fraction of blocks whose primary citation is complete — must be 1.0."""
        if not self.blocks:
            return 1.0
        complete = sum(1 for b in self.blocks if b.citation.is_complete())
        return complete / len(self.blocks)
