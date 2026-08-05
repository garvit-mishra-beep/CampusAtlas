"""RRFService — fuse the two legs into candidates (brief §6, docs/05 §3.3).

Wraps the pure `reciprocal_rank_fusion` and assembles `RetrievalCandidate`s,
carrying each source's rank and score for explainability. Governance is filled
in later by validation. RRF (not score averaging, not weighting — brief §6)
deduplicates across legs by chunk id and orders deterministically.
"""

from __future__ import annotations

from app.retrieval.rrf import RankedItem, reciprocal_rank_fusion
from app.retrieval.types import Hit, RetrievalCandidate


class RRFService:
    def fuse(
        self,
        dense_hits: list[Hit],
        sparse_hits: list[Hit],
        *,
        k: int,
        dense_weight: float = 1.0,
        sparse_weight: float = 1.0,
    ) -> list[RetrievalCandidate]:
        entries = reciprocal_rank_fusion(
            [RankedItem(chunk_id=h.chunk.id, rank=h.rank) for h in dense_hits],
            [RankedItem(chunk_id=h.chunk.id, rank=h.rank) for h in sparse_hits],
            k=k,
            dense_weight=dense_weight,
            sparse_weight=sparse_weight,
        )

        chunks = {h.chunk.id: h.chunk for h in (*dense_hits, *sparse_hits)}
        dense_scores = {h.chunk.id: h.score for h in dense_hits}
        sparse_scores = {h.chunk.id: h.score for h in sparse_hits}

        return [
            RetrievalCandidate(
                chunk=chunks[entry.chunk_id],
                rrf_score=entry.rrf_score,
                final_rank=entry.final_rank,
                dense_rank=entry.dense_rank,
                dense_score=dense_scores.get(entry.chunk_id),
                sparse_rank=entry.sparse_rank,
                sparse_score=sparse_scores.get(entry.chunk_id),
            )
            for entry in entries
        ]
