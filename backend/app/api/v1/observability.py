"""Observability endpoints (`/api/v1/observability`) — brief §11.

Admin-only (unauthorized-observability guard, brief §16): exposes the collected
metrics (in JSON / Prometheus / CSV / OpenTelemetry), recent traces, firing
alerts, and the performance/cost report. Read-only — never mutates state, never
exposes secrets or document contents.
"""

from __future__ import annotations

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse, PlainTextResponse, Response

from app.api.v1.dependencies import AdminActor
from app.core.dependencies import SettingsDep
from app.observability.alerts import AlertEngine
from app.observability.cost import CostTracker
from app.observability.exporters import prometheus_text, to_csv, to_json, to_otel
from app.observability.health import HealthMonitor
from app.observability.profiling import profiler
from app.observability.registry import registry
from app.observability.tracing import collector

router = APIRouter(prefix="/observability", tags=["observability"])


@router.get("/metrics")
async def metrics(
    _actor: AdminActor,
    fmt: str = Query(default="json", pattern="^(json|prometheus|csv|otel)$"),
) -> Response:
    if fmt == "prometheus":
        return PlainTextResponse(prometheus_text(registry), media_type="text/plain; version=0.0.4")
    if fmt == "csv":
        return PlainTextResponse(to_csv(registry), media_type="text/csv")
    if fmt == "otel":
        return JSONResponse({"resource_metrics": to_otel(registry)})
    return JSONResponse(to_json(registry))


@router.get("/traces")
async def traces(_actor: AdminActor, limit: int = Query(default=50, ge=1, le=256)) -> Response:
    return JSONResponse({"traces": collector.recent(limit)})


@router.get("/alerts")
async def alerts(_actor: AdminActor, settings: SettingsDep) -> Response:
    readiness = await HealthMonitor(settings).readiness()
    firing = AlertEngine(settings.observability).evaluate(registry, readiness=readiness)
    return JSONResponse({"count": len(firing), "alerts": [a.as_dict() for a in firing]})


@router.get("/performance")
async def performance(_actor: AdminActor, settings: SettingsDep) -> Response:
    return JSONResponse(
        {
            "performance": profiler.report(registry),
            "cost": CostTracker(settings.observability).summary(registry).as_dict(),
        }
    )
