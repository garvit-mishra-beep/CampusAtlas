"""CrossEncoderService — score prepared candidates against the query (brief §12).

The thin business service that turns prepared candidates into raw relevance
scores: it builds the (query, passage) pairs and delegates the actual batched,
timed, retried inference to `BatchInferenceService`. It returns **raw** scores in
candidate order — calibration is a separate step (brief §5), so this service
never interprets a score.
"""

from __future__ import annotations

from app.reranking.provider import RerankPair
from app.reranking.types import PreparedCandidate
from app.services.batch_inference_service import BatchInferenceService


class CrossEncoderService:
    def __init__(self, batch_inference: BatchInferenceService) -> None:
        self._batch_inference = batch_inference

    async def score(
        self,
        query: str,
        prepared: list[PreparedCandidate],
        *,
        batch_size: int,
        timeout_ms: float,
        max_retries: int,
    ) -> list[float]:
        """Raw cross-encoder scores for each prepared candidate, in order."""
        if not prepared:
            return []
        pairs = [RerankPair(query=query, passage=p.passage) for p in prepared]
        return await self._batch_inference.score(
            pairs, batch_size=batch_size, timeout_ms=timeout_ms, max_retries=max_retries
        )
