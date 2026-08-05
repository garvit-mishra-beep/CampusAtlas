"""BatchInferenceService: batching, timeout, retries, cancellation (brief §4)."""

from __future__ import annotations

import asyncio

import pytest
from app.repositories.inference import InferenceRepository
from app.reranking.errors import BatchInferenceError, RerankTimeoutError
from app.reranking.provider import CrossEncoderProvider, RerankPair
from app.services.batch_inference_service import BatchInferenceService

pytestmark = pytest.mark.asyncio


class _Provider(CrossEncoderProvider):
    def __init__(self, *, fail_first: int = 0, delay_s: float = 0.0) -> None:
        self.batch_sizes: list[int] = []
        self.calls = 0
        self._fail_first = fail_first
        self._delay_s = delay_s

    @property
    def name(self) -> str:
        return "counting"

    @property
    def version(self) -> str:
        return "1"

    async def warmup(self) -> None:
        return None

    async def health_check(self) -> bool:
        return True

    async def score_batch(self, pairs: list[RerankPair]) -> list[float]:
        self.calls += 1
        if self._delay_s:
            await asyncio.sleep(self._delay_s)
        if self.calls <= self._fail_first:
            raise BatchInferenceError("boom")
        self.batch_sizes.append(len(pairs))
        return [float(len(pairs))] * len(pairs)


def _service(provider: _Provider) -> BatchInferenceService:
    return BatchInferenceService(InferenceRepository(provider))


def _pairs(n: int) -> list[RerankPair]:
    return [RerankPair(query="q", passage=f"p{i}") for i in range(n)]


async def test_splits_into_batches() -> None:
    provider = _Provider()
    scores = await _service(provider).score(_pairs(5), batch_size=2, timeout_ms=1000, max_retries=0)
    assert len(scores) == 5
    assert provider.batch_sizes == [2, 2, 1]


async def test_empty_is_noop() -> None:
    provider = _Provider()
    assert await _service(provider).score([], batch_size=2, timeout_ms=1000, max_retries=0) == []
    assert provider.calls == 0


async def test_retries_a_transient_batch_failure() -> None:
    provider = _Provider(fail_first=1)
    scores = await _service(provider).score(_pairs(2), batch_size=2, timeout_ms=1000, max_retries=1)
    assert len(scores) == 2
    assert provider.calls == 2  # one failure, one success


async def test_raises_when_retries_exhausted() -> None:
    provider = _Provider(fail_first=5)
    with pytest.raises(BatchInferenceError):
        await _service(provider).score(_pairs(2), batch_size=2, timeout_ms=1000, max_retries=1)


async def test_timeout_raises_rerank_timeout() -> None:
    provider = _Provider(delay_s=0.05)
    with pytest.raises(RerankTimeoutError):
        await _service(provider).score(_pairs(2), batch_size=2, timeout_ms=5, max_retries=0)
