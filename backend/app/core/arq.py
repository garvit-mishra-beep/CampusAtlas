"""ARQ job-queue connection pool lifecycle + readiness probe.

Mirrors app.core.redis / app.db.session: a module-singleton pool created
during application lifespan startup, disposed on shutdown, exposed as a
FastAPI dependency. Backed by the same Redis instance as app.core.redis
(docs/03 §3) but ARQ needs its own `ArqRedis` pool object, not the plain
`redis.asyncio.Redis` client, to enqueue jobs.
"""

from __future__ import annotations

from arq.connections import ArqRedis

from app.core.config import Settings
from app.core.logging import get_logger

_logger = get_logger(__name__)

_pool: ArqRedis | None = None


def init_arq_pool(settings: Settings) -> ArqRedis:
    """Construct the ARQ Redis pool. Called once during startup.

    Deliberately does NOT use `arq.create_pool()`, which pings Redis and
    retries on failure — that would make app startup depend on Redis already
    being reachable, unlike every other client in this module set
    (app.db.session.init_engine, app.core.redis.init_redis). `ArqRedis` is a
    thin subclass of `redis.asyncio.Redis`, so `.from_url()` constructs it the
    same lazy, connect-on-first-use way. Connectivity is verified on demand by
    the `/ready` probe (check_arq).
    """

    global _pool
    if _pool is not None:
        return _pool

    _pool = ArqRedis.from_url(settings.redis.url)
    _logger.info("arq pool initialized")
    return _pool


async def dispose_arq_pool() -> None:
    """Close the ARQ pool. Called during shutdown."""

    global _pool
    if _pool is not None:
        await _pool.aclose()
        _logger.info("arq pool disposed")
    _pool = None


def get_arq_pool() -> ArqRedis:
    if _pool is None:
        raise RuntimeError("ARQ pool not initialized. Call init_arq_pool() first.")
    return _pool


async def check_arq(pool: ArqRedis) -> bool:
    """Lightweight connectivity probe for the readiness endpoint."""

    try:
        return bool(await pool.ping())
    except Exception:  # noqa: BLE001 — readiness must never raise
        _logger.warning("arq readiness check failed", exc_info=True)
        return False
