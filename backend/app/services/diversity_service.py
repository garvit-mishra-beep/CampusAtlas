"""DiversityService — relevance-dominant MMR selection (brief §7).

Thin wrapper over the pure `diversity.mmr_reorder`. Selects up to `top_k`
candidates balancing relevance against novelty, with a relevance-dominant lambda
so diversity never sacrifices relevance (brief §7).
"""

from __future__ import annotations

from app.reranking.diversity import mmr_reorder
from app.reranking.types import RerankCandidate


class DiversityService:
    def diversify(
        self, ranked: list[RerankCandidate], *, lambda_: float, top_k: int
    ) -> list[RerankCandidate]:
        """Re-select up to `top_k` candidates by MMR. Input must be sorted
        best-first."""
        return mmr_reorder(ranked, lambda_=lambda_, top_k=top_k)
