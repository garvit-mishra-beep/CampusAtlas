"""InferenceRepository — the raw-inference boundary (brief §11).

Infrastructure only: it hands (query, passage) pairs to the provider and returns
raw scores. It holds no batching policy, no calibration, no ordering — those are
business decisions owned by `BatchInferenceService` and the calibration service.
This is the single seam through which raw model scores enter the system, which is
what lets "raw scores are never exposed" (brief §5) be enforced downstream.
"""

from __future__ import annotations

from app.reranking.provider import CrossEncoderProvider, RerankPair


class InferenceRepository:
    def __init__(self, provider: CrossEncoderProvider) -> None:
        self._provider = provider

    async def score(self, pairs: list[RerankPair]) -> list[float]:
        """Raw model scores for `pairs`, in order. Empty in → empty out."""
        return await self._provider.score_batch(pairs)
