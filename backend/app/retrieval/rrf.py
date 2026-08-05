"""Reciprocal Rank Fusion — pure, deterministic (brief §6, docs/05 §3.3).

    score(d) = Σ_{r ∈ {dense, sparse}} 1 / (k + rank_r(d))

RRF fuses on *rank*, not raw score, so no cross-scale weighting is needed
(ADR-004). This module is intentionally free of I/O and of the chunk model — it
fuses ranked id lists, so it is trivially testable and cannot be a latency
surprise.

Determinism (brief §6): ties in the fused score are broken by chunk id, so the
same inputs always yield the same order regardless of dict/set iteration.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RankedItem:
    """One (id, rank) pair from a single leg's result list. `rank` is 1-indexed."""

    chunk_id: uuid.UUID
    rank: int


@dataclass(frozen=True, slots=True)
class FusionEntry:
    """A fused result: its RRF score, final rank, and where it came from."""

    chunk_id: uuid.UUID
    rrf_score: float
    final_rank: int
    dense_rank: int | None
    sparse_rank: int | None


def reciprocal_rank_fusion(
    dense: list[RankedItem],
    sparse: list[RankedItem],
    *,
    k: int,
    dense_weight: float = 1.0,
    sparse_weight: float = 1.0,
) -> list[FusionEntry]:
    """Fuse two ranked lists with RRF. Duplicates across legs are merged; the
    result is sorted by RRF score descending, ties broken by chunk id."""

    dense_rank = {item.chunk_id: item.rank for item in dense}
    sparse_rank = {item.chunk_id: item.rank for item in sparse}

    scores: dict[uuid.UUID, float] = {}
    for item in dense:
        scores[item.chunk_id] = scores.get(item.chunk_id, 0.0) + dense_weight * (1.0 / (k + item.rank))
    for item in sparse:
        scores[item.chunk_id] = scores.get(item.chunk_id, 0.0) + sparse_weight * (1.0 / (k + item.rank))

    # Deterministic: score desc, then chunk id asc as a stable tie-break.
    ordered = sorted(scores.items(), key=lambda pair: (-pair[1], str(pair[0])))

    return [
        FusionEntry(
            chunk_id=chunk_id,
            rrf_score=score,
            final_rank=index,
            dense_rank=dense_rank.get(chunk_id),
            sparse_rank=sparse_rank.get(chunk_id),
        )
        for index, (chunk_id, score) in enumerate(ordered, start=1)
    ]
