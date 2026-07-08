"""Health endpoints — liveness, readiness, and detailed system health."""

import logging
import time
from typing import Optional

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from qdrant_client import QdrantClient
from sqlalchemy import text

from app.core.config import settings
from app.core.metrics import infrastructure_status, application_uptime_seconds, _start_time
from app.db.session import async_engine, engine

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    """Liveness — used by Docker, ECS, load balancers. Cheap."""
    return {"status": "ok"}


@router.get("/health/live")
async def health_live():
    """Explicit liveness probe (alias)."""
    return {"status": "ok", "version": "1.0.0", "uptime_seconds": time.time() - _start_time}


async def _check_postgres() -> dict:
    start = time.time()
    try:
        import asyncio
        async with asyncio.timeout(5):
            async with async_engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        latency = (time.time() - start) * 1000
        infrastructure_status.labels(component="postgres").set(1)
        return {"status": "ok", "latency_ms": round(latency, 2), "last_checked": time.time()}
    except asyncio.TimeoutError:
        infrastructure_status.labels(component="postgres").set(0)
        return {"status": "error", "error": "Connection timed out", "last_checked": time.time()}
    except Exception as exc:
        infrastructure_status.labels(component="postgres").set(0)
        return {"status": "error", "error": str(exc), "last_checked": time.time()}


def _check_redis() -> dict:
    start = time.time()
    try:
        import redis
        client = redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=5, socket_timeout=5)
        client.ping()
        latency = (time.time() - start) * 1000
        infrastructure_status.labels(component="redis").set(1)
        return {"status": "ok", "latency_ms": round(latency, 2), "last_checked": time.time()}
    except Exception as exc:
        infrastructure_status.labels(component="redis").set(0)
        return {"status": "error", "error": str(exc), "last_checked": time.time()}


def _check_qdrant() -> dict:
    start = time.time()
    try:
        client = QdrantClient(url=settings.QDRANT_URL, api_key=settings.QDRANT_API_KEY, timeout=5)
        client.get_collections()
        latency = (time.time() - start) * 1000
        infrastructure_status.labels(component="qdrant").set(1)
        return {"status": "ok", "latency_ms": round(latency, 2), "last_checked": time.time()}
    except Exception as exc:
        infrastructure_status.labels(component="qdrant").set(0)
        return {"status": "error", "error": str(exc), "last_checked": time.time()}


_EMBEDDING_CACHE = None

def _check_embedding_model() -> dict:
    global _EMBEDDING_CACHE
    start = time.time()
    try:
        if _EMBEDDING_CACHE is None:
            from sentence_transformers import SentenceTransformer
            _EMBEDDING_CACHE = SentenceTransformer("BAAI/bge-large-en-v1.5")
        model = _EMBEDDING_CACHE
        model.encode("health check", normalize_embeddings=True)
        latency = (time.time() - start) * 1000
        return {"status": "ok", "latency_ms": round(latency, 2), "last_checked": time.time()}
    except Exception as exc:
        return {"status": "error", "error": str(exc), "last_checked": time.time()}


def _check_generation_model() -> dict:
    start = time.time()
    try:
        import concurrent.futures
        from app.generation.service import create_generation_service
        svc = create_generation_service()
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(svc.is_available)
            available = future.result(timeout=10)
        latency = (time.time() - start) * 1000
        if available:
            return {"status": "ok", "latency_ms": round(latency, 2), "last_checked": time.time()}
        return {"status": "error", "error": "Generation model not available", "last_checked": time.time()}
    except concurrent.futures.TimeoutError:
        return {"status": "error", "error": "Generation model check timed out", "last_checked": time.time()}
    except Exception as exc:
        return {"status": "error", "error": str(exc), "last_checked": time.time()}


async def _check_worker() -> dict:
    start = time.time()
    try:
        from temporalio.client import Client as TemporalClient
        client = await TemporalClient.connect(target_host=settings.TEMPORAL_HOST, timeout=5)
        latency = (time.time() - start) * 1000
        infrastructure_status.labels(component="temporal").set(1)
        return {"status": "ok", "latency_ms": round(latency, 2), "last_checked": time.time()}
    except Exception as exc:
        infrastructure_status.labels(component="temporal").set(0)
        return {"status": "error", "error": str(exc), "last_checked": time.time()}


@router.get("/health/ready")
async def readiness():
    """Readiness — returns 200 only when all dependencies are reachable.

    Used by ECS / load balancers to gate traffic. A failing dependency
    here does NOT take down the container; the orchestrator can decide
    to keep us out of rotation.
    """
    checks = {
        "postgres": await _check_postgres(),
        "redis": _check_redis(),
        "qdrant": _check_qdrant(),
        "embedding_model": _check_embedding_model(),
        "generation_model": _check_generation_model(),
        "worker": await _check_worker(),
    }
    all_ok = all(v["status"] == "ok" for v in checks.values())
    return JSONResponse(
        status_code=200 if all_ok else 503,
        content={
            "status": "ready" if all_ok else "degraded",
            "checks": checks,
        },
    )



