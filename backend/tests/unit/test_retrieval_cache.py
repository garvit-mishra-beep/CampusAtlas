"""RetrievalCache tests (brief §16) — L1/L2 and fingerprint stability.

The governance-safety guarantee (re-validation on hit) is exercised at the
orchestrator level; here we cover the cache mechanics: TTL, LRU eviction,
fingerprint sensitivity, and that a governance decision is never stored.
"""

from __future__ import annotations

import time
import uuid

import pytest
from app.core.config import get_settings
from app.retrieval.types import (
    GovernanceDecision,
    MetadataFilter,
    RetrievalCandidate,
    RetrievalFilterSpec,
    RetrievalRequest,
)
from app.services.retrieval_cache import CachedCandidate, RetrievalCache, _TTLCache

pytestmark = pytest.mark.asyncio


def _settings(**overrides):
    return get_settings().retrieval.model_copy(update=overrides)


def _candidate() -> RetrievalCandidate:
    from types import SimpleNamespace

    chunk = SimpleNamespace(id=uuid.uuid4())
    return RetrievalCandidate(
        chunk=chunk,  # type: ignore[arg-type]
        rrf_score=0.5,
        final_rank=1,
        dense_rank=1,
        dense_score=0.9,
        sparse_rank=2,
        sparse_score=0.7,
        governance=GovernanceDecision(
            True, uuid.uuid4(), __import__("datetime").datetime.now(), "active", "r"
        ),
    )


# --- L1 TTL / LRU -----------------------------------------------------------


def test_l1_returns_stored_value() -> None:
    cache = _TTLCache(max_size=4, ttl_seconds=60)
    value = [CachedCandidate("a", 0.5, 1, 1, 0.9, None, None)]
    cache.set("k", value)
    assert cache.get("k") == value


def test_l1_expires_after_ttl() -> None:
    cache = _TTLCache(max_size=4, ttl_seconds=0)
    cache.set("k", [])
    time.sleep(0.001)
    assert cache.get("k") is None


def test_l1_evicts_least_recently_used() -> None:
    cache = _TTLCache(max_size=2, ttl_seconds=60)
    cache.set("a", [])
    cache.set("b", [])
    cache.get("a")  # touch a → b is now LRU
    cache.set("c", [])  # evicts b
    assert cache.get("b") is None
    assert cache.get("a") is not None
    assert cache.get("c") is not None


def test_l1_miss_returns_none() -> None:
    assert _TTLCache(4, 60).get("absent") is None


# --- fingerprint ------------------------------------------------------------


def _key(**request_kw):
    inst = request_kw.pop("institution_id", uuid.uuid4())
    request = RetrievalRequest(
        query=request_kw.pop("query", "q"), institution_id=inst, **request_kw
    )
    spec = RetrievalFilterSpec(inst, __import__("datetime").datetime.now(), request.filters)
    return RetrievalCache.fingerprint(
        request,
        spec,
        model="m",
        model_version="1",
        candidate_limit=30,
        dense_top_k=100,
        sparse_top_k=100,
        rrf_k=60,
        threshold=0.0,
    )


def test_fingerprint_is_stable_for_equal_queries() -> None:
    inst = uuid.uuid4()
    assert _key(query="Attendance?", institution_id=inst) == _key(
        query="  attendance?  ", institution_id=inst
    )


def test_fingerprint_differs_by_institution() -> None:
    assert _key(institution_id=uuid.uuid4()) != _key(institution_id=uuid.uuid4())


def test_fingerprint_differs_by_filters() -> None:
    inst = uuid.uuid4()
    plain = _key(institution_id=inst)
    filtered = _key(institution_id=inst, filters=MetadataFilter(department="CSE"))
    assert plain != filtered


# --- L1+L2 via the cache object --------------------------------------------


async def test_get_miss_returns_none() -> None:
    cache = RetrievalCache(_settings())
    assert await cache.get("nope") is None


async def test_set_then_get_roundtrips_l1() -> None:
    cache = RetrievalCache(_settings())
    await cache.set("k", [_candidate()])
    hit = await cache.get("k")
    assert hit is not None and len(hit) == 1
    # A cached entry is governance-free — it stores only the ranking.
    assert not hasattr(hit[0], "governance")


class _FakeRedis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    async def get(self, key: str):  # noqa: ANN201
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.store[key] = value


async def test_l2_promotes_into_l1() -> None:
    redis = _FakeRedis()
    writer = RetrievalCache(_settings(), redis=redis)
    await writer.set("k", [_candidate()])
    assert "k" in redis.store  # written to L2

    # A fresh cache instance (cold L1) reads from L2 and promotes.
    reader = RetrievalCache(_settings(), redis=redis)
    hit = await reader.get("k")
    assert hit is not None and len(hit) == 1


async def test_l2_write_failure_never_breaks_the_query() -> None:
    class _BrokenRedis(_FakeRedis):
        async def set(self, key, value, ex=None):  # noqa: ANN001
            raise RuntimeError("redis down")

    cache = RetrievalCache(_settings(), redis=_BrokenRedis())
    await cache.set("k", [_candidate()])  # must not raise
    assert await cache.get("k") is not None  # still in L1
