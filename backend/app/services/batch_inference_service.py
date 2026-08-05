"""BatchInferenceService — batched cross-encoder inference (brief §4).

Owns the *policy* around raw inference: split the pairs into batches, bound each
batch by a timeout, retry a transient batch failure a configured number of times,
and cancel cleanly on timeout. It never scores serially when batching is
available (brief §4) and never calibrates — it returns raw scores in input order
for the calibration layer to interpret.

Timeouts are not retried: a batch that timed out will time out again, so a
timeout surfaces immediately as `RerankTimeoutError` (the orchestrator then falls
back to the Hybrid ordering). Only `BatchInferenceError` is retried.
"""

from __future__ import annotations

import asyncio

from app.core.logging import get_logger
from app.repositories.inference import InferenceRepository
from app.reranking.errors import BatchInferenceError, RerankTimeoutError
from app.reranking.provider import RerankPair

_logger = get_logger(__name__)


class BatchInferenceService:
    def __init__(self, inference: InferenceRepository) -> None:
        self._inference = inference

    async def score(
        self, pairs: list[RerankPair], *, batch_size: int, timeout_ms: float, max_retries: int
    ) -> list[float]:
        if not pairs:
            return []
        batch_size = max(1, batch_size)
        timeout_s = timeout_ms / 1000
        scores: list[float] = []
        for start in range(0, len(pairs), batch_size):
            batch = pairs[start : start + batch_size]
            scores.extend(await self._score_batch(batch, timeout_s, max_retries))
        return scores

    async def _score_batch(
        self, batch: list[RerankPair], timeout_s: float, max_retries: int
    ) -> list[float]:
        attempt = 0
        while True:
            try:
                return await asyncio.wait_for(self._inference.score(batch), timeout=timeout_s)
            except TimeoutError as exc:
                _logger.warning("reranker batch timed out", extra={"batch_size": len(batch)})
                raise RerankTimeoutError("reranker inference timed out") from exc
            except BatchInferenceError:
                if attempt >= max_retries:
                    raise
                attempt += 1
                _logger.warning(
                    "reranker batch failed; retrying",
                    extra={"attempt": attempt, "batch_size": len(batch)},
                )
