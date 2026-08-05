"""MinIO (S3-compatible) object storage client lifecycle + readiness probe.

Mirrors the DB engine / Redis client lifecycle pattern (app.db.session,
app.core.redis): a module-singleton client created during application
lifespan startup, disposed on shutdown, and exposed as a FastAPI dependency.

The `minio` SDK is synchronous; blocking calls are wrapped with
`asyncio.to_thread` at the call site (see app.repositories.storage), not here —
this module only owns client construction and the bucket-exists readiness
check.
"""

from __future__ import annotations

import asyncio

from minio import Minio

from app.core.config import Settings
from app.core.logging import get_logger

_logger = get_logger(__name__)

_client: Minio | None = None


def init_storage_client(settings: Settings) -> Minio:
    """Construct the MinIO client. Called once during startup.

    Mirrors app.db.session.init_engine / app.core.redis.init_redis: this only
    builds the client object, it does not verify connectivity — no network
    call happens here, so app startup never depends on MinIO already being
    reachable. Connectivity is verified on demand by the `/ready` probe
    (check_storage) and bucket existence is ensured lazily by
    app.repositories.storage on first write, not eagerly at startup.
    """

    global _client
    if _client is not None:
        return _client

    _client = Minio(
        settings.storage.endpoint,
        access_key=settings.storage.access_key,
        secret_key=settings.storage.secret_key,
        secure=settings.storage.secure,
        region=settings.storage.region,
    )
    _logger.info("storage client initialized", extra={"bucket": settings.storage.bucket})
    return _client


async def dispose_storage_client() -> None:
    """Drop the module-held reference. Called during shutdown.

    The `minio` SDK holds an internal `urllib3` pool manager with no explicit
    async-safe close; dropping the reference lets it be garbage-collected like
    any other pooled HTTP client at process exit.
    """

    global _client
    _client = None
    _logger.info("storage client disposed")


def get_storage_client() -> Minio:
    if _client is None:
        raise RuntimeError("Storage client not initialized. Call init_storage_client() first.")
    return _client


async def check_storage(client: Minio, bucket: str) -> bool:
    """Lightweight connectivity probe for the readiness endpoint."""

    try:
        return await asyncio.to_thread(client.bucket_exists, bucket)
    except Exception:  # noqa: BLE001 — readiness must never raise
        _logger.warning("storage readiness check failed", exc_info=True)
        return False
