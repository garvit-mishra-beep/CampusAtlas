"""Health monitoring (brief §5) — liveness / readiness / startup.

Liveness and startup are dependency-free (the process is up / initialised);
readiness probes every external dependency and reports per-component status, so a
load balancer can pull an unhealthy instance. Each check is guarded — a probe
never raises.
"""

from __future__ import annotations

from app.core.config import Settings
from app.core.logging import get_logger

_logger = get_logger(__name__)


class HealthMonitor:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def liveness(self) -> bool:
        return True

    def startup(self) -> bool:
        return True

    async def readiness(self) -> dict[str, bool]:
        return {
            "database": await self._check_database(),
            "redis": await self._check_redis(),
            "storage": await self._check_storage(),
            "queue": await self._check_queue(),
        }

    async def _check_database(self) -> bool:
        try:
            from app.db.session import check_database, get_engine

            return await check_database(get_engine())
        except Exception:  # noqa: BLE001 - readiness must never raise
            return False

    async def _check_redis(self) -> bool:
        try:
            from app.core.redis import check_redis, get_redis

            return await check_redis(get_redis())
        except Exception:  # noqa: BLE001
            return False

    async def _check_storage(self) -> bool:
        try:
            from app.core.storage import check_storage, get_storage_client

            return await check_storage(get_storage_client(), self._settings.storage.bucket)
        except Exception:  # noqa: BLE001
            return False

    async def _check_queue(self) -> bool:
        try:
            from app.core.arq import check_arq, get_arq_pool

            return await check_arq(get_arq_pool())
        except Exception:  # noqa: BLE001
            return False
