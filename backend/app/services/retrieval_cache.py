"""RetrievalCache — L1 memory + optional L2 Redis (brief §16).

The cache stores only the *ranking* of a query (chunk ids + scores + ranks). It
NEVER stores a governance decision. On every hit the orchestrator re-loads the
chunks and re-runs the live governance check, so a cached result can never
surface a document that has since been superseded or retired — satisfying
"never cache governance decisions independently of document state".

The fingerprint includes the embedding model + version, so a model upgrade
(ADR-006) transparently invalidates the whole cache.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import OrderedDict
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

from app.core.config import RetrievalSettings

if TYPE_CHECKING:
    from redis.asyncio import Redis
from app.core.logging import get_logger
from app.retrieval.types import RetrievalCandidate, RetrievalFilterSpec, RetrievalRequest

_logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class CachedCandidate:
    """A cached ranking entry — deliberately governance-free."""

    chunk_id: str
    rrf_score: float
    final_rank: int
    dense_rank: int | None
    dense_score: float | None
    sparse_rank: int | None
    sparse_score: float | None

    @classmethod
    def from_candidate(cls, candidate: RetrievalCandidate) -> CachedCandidate:
        return cls(
            chunk_id=str(candidate.chunk.id),
            rrf_score=candidate.rrf_score,
            final_rank=candidate.final_rank,
            dense_rank=candidate.dense_rank,
            dense_score=candidate.dense_score,
            sparse_rank=candidate.sparse_rank,
            sparse_score=candidate.sparse_score,
        )


class _TTLCache:
    """A tiny size-bounded, TTL LRU. Process-local (L1)."""

    def __init__(self, max_size: int, ttl_seconds: int) -> None:
        self._max_size = max_size
        self._ttl = ttl_seconds
        self._store: OrderedDict[str, tuple[float, list[CachedCandidate]]] = OrderedDict()

    def get(self, key: str) -> list[CachedCandidate] | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() >= expires_at:
            del self._store[key]
            return None
        self._store.move_to_end(key)
        return value

    def set(self, key: str, value: list[CachedCandidate]) -> None:
        self._store[key] = (time.monotonic() + self._ttl, value)
        self._store.move_to_end(key)
        while len(self._store) > self._max_size:
            self._store.popitem(last=False)


class RetrievalCache:
    def __init__(self, settings: RetrievalSettings, redis: Redis | None = None) -> None:
        self._settings = settings
        self._l1 = _TTLCache(settings.cache_l1_size, settings.cache_l1_ttl_seconds)
        self._redis = redis

    @staticmethod
    def fingerprint(
        request: RetrievalRequest,
        spec: RetrievalFilterSpec,
        *,
        model: str,
        model_version: str,
        candidate_limit: int,
        dense_top_k: int,
        sparse_top_k: int,
        rrf_k: int,
        threshold: float,
    ) -> str:
        payload = {
            "q": request.query.strip().lower(),
            "inst": str(spec.institution_id),
            "filters": {**request.filters.modelled_fields()},
            "dk": dense_top_k,
            "sk": sparse_top_k,
            "rrf": rrf_k,
            "thr": threshold,
            "limit": candidate_limit,
            "model": model,
            "model_version": model_version,
        }
        blob = json.dumps(payload, sort_keys=True, default=str)
        return "retrieval:" + hashlib.sha256(blob.encode()).hexdigest()

    async def get(self, key: str) -> list[CachedCandidate] | None:
        hit = self._l1.get(key)
        if hit is not None:
            return hit
        if self._redis is not None:
            raw = await self._redis.get(key)
            if raw is not None:
                value = [CachedCandidate(**item) for item in json.loads(raw)]
                self._l1.set(key, value)
                return value
        return None

    async def set(self, key: str, candidates: list[RetrievalCandidate]) -> None:
        value = [CachedCandidate.from_candidate(c) for c in candidates]
        self._l1.set(key, value)
        if self._redis is not None:
            try:
                await self._redis.set(
                    key,
                    json.dumps([asdict(c) for c in value]),
                    ex=self._settings.cache_l2_ttl_seconds,
                )
            except Exception:  # noqa: BLE001 - cache writes must never fail a query
                _logger.warning("L2 retrieval cache write failed", exc_info=True)
