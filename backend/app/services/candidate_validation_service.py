"""CandidateValidationService — the post-fusion gate (brief §7).

Rejects candidates that are:
  * duplicates (same chunk id — RRF already merges, this is defence in depth);
  * no longer governed — the version was superseded/retired between the vector
    search and now, so a live governance re-check (join on document_versions,
    docs/04 §3.2) drops it. This is what makes the caching guarantee safe: a
    cached candidate is only ever returned if it still passes governance NOW;
  * missing mandatory governance metadata.

Survivors are re-ranked contiguously, truncated to the candidate limit, and
stamped with their governance decision + retrieval reason (brief §8).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.logging import get_logger
from app.models.chunk import Chunk
from app.retrieval.types import (
    GovernanceDecision,
    RetrievalCandidate,
    RetrievalFilterSpec,
)

_logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class DroppedCandidate:
    chunk_id: str
    reason: str


@dataclass(slots=True)
class ValidationResult:
    valid: list[RetrievalCandidate]
    dropped: list[DroppedCandidate]


class CandidateValidationService:
    async def validate(
        self,
        candidates: list[RetrievalCandidate],
        *,
        spec: RetrievalFilterSpec,
        governed: dict,  # noqa: ANN401 - dict[uuid.UUID, Chunk] from RetrievalRepository
        limit: int,
        applied_filters: dict[str, object],
    ) -> ValidationResult:
        """`governed` is the live set of still-governed chunks for these ids,
        produced by RetrievalRepository.load_governed and passed in so this
        service does no data access of its own."""

        valid: list[RetrievalCandidate] = []
        dropped: list[DroppedCandidate] = []
        seen: set = set()

        for candidate in candidates:
            chunk_id = candidate.chunk.id
            if chunk_id in seen:
                dropped.append(DroppedCandidate(str(chunk_id), "duplicate"))
                continue
            seen.add(chunk_id)

            if chunk_id not in governed:
                # Superseded/retired/institution-mismatch since retrieval.
                dropped.append(DroppedCandidate(str(chunk_id), "governance: not active"))
                continue

            live = governed[chunk_id]
            if not self._has_required_metadata(live):
                dropped.append(DroppedCandidate(str(chunk_id), "missing governance metadata"))
                continue

            # Replace the (possibly cached) chunk with the freshly-loaded one.
            candidate.chunk = live
            candidate.governance = GovernanceDecision(
                active=True,
                institution_id=live.institution_id,
                effective_date=live.effective_date,
                lifecycle_status="active",
                reason="active version, institution match, effective",
            )
            candidate.filters_applied = applied_filters
            candidate.reason = self._reason(candidate)
            valid.append(candidate)

        # Re-rank contiguously in fusion order, then truncate to the pool size.
        valid = valid[:limit]
        for rank, candidate in enumerate(valid, start=1):
            candidate.final_rank = rank

        if dropped:
            _logger.info(
                "candidate validation dropped candidates",
                extra={"dropped": len(dropped), "kept": len(valid)},
            )
        return ValidationResult(valid=valid, dropped=dropped)

    @staticmethod
    def _has_required_metadata(chunk: Chunk) -> bool:
        return (
            chunk.institution_id is not None
            and chunk.effective_date is not None
            and chunk.language is not None
            and chunk.source_priority is not None
        )

    @staticmethod
    def _reason(candidate: RetrievalCandidate) -> str:
        parts = []
        if candidate.dense_rank is not None:
            parts.append(f"dense#{candidate.dense_rank}")
        if candidate.sparse_rank is not None:
            parts.append(f"sparse#{candidate.sparse_rank}")
        legs = " + ".join(parts) if parts else "unranked"
        return f"matched {legs}; RRF={candidate.rrf_score:.6f}; governance=active"
