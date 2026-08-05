"""Operational endpoints: liveness, readiness, version.

These are intentionally unversioned (mounted at root, not under /api/v1): they
describe the *process*, not the product API, and orchestration tooling
(Docker/compose healthchecks, load balancers) expects them at stable paths.

- GET /health   liveness — the process is up and serving. No dependency checks.
- GET /ready    readiness — dependencies (DB, Redis) are reachable; used to gate
                traffic. Returns 503 when a dependency is down so a load
                balancer can pull the instance out of rotation.
- GET /version  build/version + environment, for debugging deployed instances.
"""

from __future__ import annotations

from fastapi import APIRouter, Response, status
from fastapi.responses import PlainTextResponse

from app import __version__
from app.api.schemas import (
    ComponentStatus,
    HealthResponse,
    ReadinessResponse,
    VersionResponse,
)
from app.core.arq import check_arq, get_arq_pool
from app.core.dependencies import SettingsDep
from app.core.redis import check_redis, get_redis
from app.core.storage import check_storage, get_storage_client
from app.db.session import check_database, get_engine
from app.observability.exporters import prometheus_text
from app.observability.health import HealthMonitor
from app.observability.registry import registry

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Liveness: the process is running. Deliberately dependency-free."""

    return HealthResponse(status="ok")


@router.get("/ready", response_model=ReadinessResponse)
async def ready(response: Response, settings: SettingsDep) -> ReadinessResponse:
    """Readiness: verify DB, Redis, storage, and the job queue are reachable
    before accepting traffic."""

    db_ok = await check_database(get_engine())
    redis_ok = await check_redis(get_redis())
    storage_ok = await check_storage(get_storage_client(), settings.storage.bucket)
    queue_ok = await check_arq(get_arq_pool())

    all_ok = db_ok and redis_ok and storage_ok and queue_ok
    if not all_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if all_ok else "not_ready",
        components=ComponentStatus(
            database=db_ok, redis=redis_ok, storage=storage_ok, queue=queue_ok
        ),
    )


# --- Phase 10 observability probes + scrape endpoint ------------------------
# Kubernetes-style probes (brief §5). `/health` and `/ready` above are retained
# as aliases for backward compatibility (ADR-012 D1).


@router.get("/health/live", response_model=HealthResponse)
async def health_live() -> HealthResponse:
    """Liveness probe: the process is up. Dependency-free."""
    return HealthResponse(status="ok")


@router.get("/health/startup", response_model=HealthResponse)
async def health_startup(settings: SettingsDep) -> HealthResponse:
    """Startup probe: initialisation complete (the app is constructed/serving)."""
    return HealthResponse(status="ok" if HealthMonitor(settings).startup() else "starting")


@router.get("/health/ready", response_model=ReadinessResponse)
async def health_ready(response: Response, settings: SettingsDep) -> ReadinessResponse:
    """Readiness probe: every dependency reachable; 503 when any is down."""
    components = await HealthMonitor(settings).readiness()
    all_ok = all(components.values())
    if not all_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="ready" if all_ok else "not_ready",
        components=ComponentStatus(
            database=components["database"],
            redis=components["redis"],
            storage=components["storage"],
            queue=components["queue"],
        ),
    )


@router.get("/metrics")
async def metrics() -> PlainTextResponse:
    """Prometheus text exposition of all collected metrics (scrape endpoint)."""
    return PlainTextResponse(
        prometheus_text(registry), media_type="text/plain; version=0.0.4; charset=utf-8"
    )


@router.get("/version", response_model=VersionResponse)
async def version(settings: SettingsDep) -> VersionResponse:
    """Report application name, version, and deployment environment."""

    return VersionResponse(
        name=settings.app_name,
        version=__version__,
        environment=settings.environment.value,
    )


@router.get("/build")
async def build() -> dict[str, str]:
    """Build metadata (version, git SHA, build time) — Phase 11 brief §19."""
    from app.core.build_info import build_info

    return build_info()


@router.get("/status")
async def status_summary(settings: SettingsDep) -> dict[str, object]:
    """Aggregate operational status: build, uptime, environment, readiness."""
    from app.core.build_info import build_info, uptime_seconds

    components = await HealthMonitor(settings).readiness()
    return {
        "build": build_info(),
        "environment": settings.environment.value,
        "uptime_seconds": uptime_seconds(),
        "ready": all(components.values()),
        "components": components,
    }
