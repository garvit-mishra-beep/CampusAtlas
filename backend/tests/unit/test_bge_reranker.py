"""BGERerankerProvider adapter, exercised against a fake FlagEmbedding module.

The real bge-reranker-v2-m3 weights are never downloaded in CI; instead we inject
a fake `FlagEmbedding.FlagReranker` so the adapter's load / score / warmup /
health / error paths are all covered without torch. The real model is exercised
only in an ops smoke test (skipped by default)."""

from __future__ import annotations

import sys
import types

import pytest
from app.core.config import get_settings
from app.reranking.bge_reranker import BGERerankerProvider
from app.reranking.errors import ModelUnavailableError
from app.reranking.provider import RerankPair

pytestmark = pytest.mark.asyncio

MODEL = "BAAI/bge-reranker-v2-m3"


def _fake_flagembedding(*, raise_on_init: bool = False) -> types.ModuleType:
    module = types.ModuleType("FlagEmbedding")

    class FakeReranker:
        def __init__(self, model, use_fp16=False, devices="cpu"):  # noqa: ANN001
            if raise_on_init:
                raise RuntimeError("weights missing")

        def compute_score(self, inputs, batch_size, max_length, normalize):  # noqa: ANN001
            # bge returns a bare float for a single pair, a list otherwise.
            if len(inputs) == 1:
                return 0.5
            return [float(i) for i in range(len(inputs))]

    module.FlagReranker = FakeReranker  # type: ignore[attr-defined]
    return module


def _provider() -> BGERerankerProvider:
    return BGERerankerProvider(MODEL, get_settings().reranking)


async def test_scores_a_batch(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "FlagEmbedding", _fake_flagembedding())
    provider = _provider()
    scores = await provider.score_batch(
        [RerankPair("q", "p0"), RerankPair("q", "p1"), RerankPair("q", "p2")]
    )
    assert scores == [0.0, 1.0, 2.0]


async def test_single_pair_float_is_wrapped(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "FlagEmbedding", _fake_flagembedding())
    scores = await _provider().score_batch([RerankPair("q", "only")])
    assert scores == [0.5]


async def test_empty_batch_is_noop(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "FlagEmbedding", _fake_flagembedding())
    assert await _provider().score_batch([]) == []


async def test_warmup_and_health(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "FlagEmbedding", _fake_flagembedding())
    provider = _provider()
    await provider.warmup()
    assert await provider.health_check() is True
    assert provider.name == MODEL
    assert provider.version == "1"


async def test_missing_extra_raises_model_unavailable(monkeypatch) -> None:
    # A None entry in sys.modules makes `from FlagEmbedding import ...` raise ImportError.
    monkeypatch.setitem(sys.modules, "FlagEmbedding", None)
    provider = _provider()
    assert await provider.health_check() is False
    with pytest.raises(ModelUnavailableError):
        await provider.score_batch([RerankPair("q", "p")])


async def test_load_failure_raises_model_unavailable(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "FlagEmbedding", _fake_flagembedding(raise_on_init=True))
    with pytest.raises(ModelUnavailableError):
        await _provider().score_batch([RerankPair("q", "p")])
