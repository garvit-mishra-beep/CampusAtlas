"""Artifact cache — deterministic keys, TTL, and version-based invalidation.

Because a cache key embeds the corpus/prompt/evaluation versions (see
`compute_cache_key`), a version bump changes the key and the old entry is simply
never read again — the cache cannot serve an artifact built against stale inputs.
This in-memory implementation is the default; a Redis-backed one can implement the
same tiny surface later.
"""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass(slots=True)
class _Entry:
    value: str
    expires_at: float | None


class InMemoryArtifactCache:
    def __init__(self, *, default_ttl_seconds: int | None = 3600) -> None:
        self._store: dict[str, _Entry] = {}
        self._default_ttl = default_ttl_seconds
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> str | None:
        entry = self._store.get(key)
        if entry is None:
            self.misses += 1
            return None
        if entry.expires_at is not None and time.monotonic() >= entry.expires_at:
            del self._store[key]
            self.misses += 1
            return None
        self.hits += 1
        return entry.value

    def set(self, key: str, value: str, *, ttl_seconds: int | None = -1) -> None:
        ttl = self._default_ttl if ttl_seconds == -1 else ttl_seconds
        expires = time.monotonic() + ttl if ttl is not None else None
        self._store[key] = _Entry(value=value, expires_at=expires)

    def invalidate(self, key: str) -> None:
        self._store.pop(key, None)

    def invalidate_prefix(self, prefix: str) -> int:
        """Manual/corpus/prompt-version invalidation of a family of keys."""
        keys = [k for k in self._store if k.startswith(prefix)]
        for k in keys:
            del self._store[k]
        return len(keys)

    def clear(self) -> None:
        self._store.clear()

    @property
    def hit_ratio(self) -> float:
        total = self.hits + self.misses
        return (self.hits / total) if total else 0.0
