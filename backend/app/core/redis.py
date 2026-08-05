"""Redis client lifecycle + readiness probe.

Redis backs the ARQ job queue and query/embedding cache (docs/03 §3). Phase 1
wires only the connection and a health probe — no queue jobs or cache reads/
writes exist yet. The client is an async `redis.asyncio` connection pool held as
a module singleton, mirroring the DB engine's lifecycle.
"""

from __future__ import annotations

from redis.asyncio import Redis

from app.core.config import Settings
from app.core.logging import get_logger

_logger = get_logger(__name__)

_client: Redis | None = None


def init_redis(settings: Settings) -> Redis:
    """Create the Redis client. Called once during startup."""

    global _client
    if _client is not None:
        return _client
    _client = Redis.from_url(settings.redis.url, encoding="utf-8", decode_responses=True)
    _logger.info("redis client initialized")
    return _client


async def dispose_redis() -> None:
    """Close the Redis client and its pool. Called during shutdown."""

    global _client
    if _client is not None:
        await _client.aclose()
        _logger.info("redis client disposed")
    _client = None


def get_redis() -> Redis:
    if _client is None:
        raise RuntimeError("Redis client not initialized. Call init_redis() first.")
    return _client


async def check_redis(client: Redis) -> bool:
    """Lightweight connectivity probe for the readiness endpoint."""

    try:
        return bool(await client.ping())
    except Exception:  # noqa: BLE001 — readiness must never raise
        _logger.warning("redis readiness check failed", exc_info=True)
        return False
