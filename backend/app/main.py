"""FastAPI application factory + lifespan.

Composition root: wires configuration, logging, DB/Redis lifecycle, middleware,
exception handlers, and routers into a single app. Nothing here contains
business logic — later phases add services behind the routers, not code here.

The lifespan context manager owns resource setup/teardown (Twelve-Factor IX,
disposability): engine and Redis pools are created on startup and disposed on
shutdown, so no connection leaks across reloads/restarts.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api.router import api_v1_router, system_router
from app.core.arq import dispose_arq_pool, init_arq_pool
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import RequestContextMiddleware
from app.core.redis import dispose_redis, init_redis
from app.core.storage import dispose_storage_client, init_storage_client
from app.db.session import dispose_engine, init_engine

_logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup/shutdown: initialize and dispose external resources."""

    settings: Settings = app.state.settings
    _logger.info(
        "starting CampusAtlas API",
        extra={"version": __version__, "environment": settings.environment.value},
    )
    engine = init_engine(settings)
    init_redis(settings)
    init_storage_client(settings)
    init_arq_pool(settings)
    # Observability: capture slow SQL on the live engine (Phase 10, non-invasive).
    from app.observability.profiling import instrument_sql

    instrument_sql(engine)
    try:
        yield
    finally:
        _logger.info("shutting down CampusAtlas API")
        await dispose_arq_pool()
        await dispose_storage_client()
        await dispose_redis()
        await dispose_engine()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application.

    Accepts an optional `settings` override so tests can inject configuration
    without touching the process environment.
    """

    settings = settings or get_settings()
    configure_logging(level=settings.log_level, json_output=settings.log_json)

    # Production config validation (Phase 11, rule #4): fail startup on insecure
    # production configuration rather than serving it.
    from app.core.config import production_config_problems

    problems = production_config_problems(settings)
    if problems:
        raise RuntimeError("Insecure production configuration: " + "; ".join(problems))

    # Observability (Phase 10): harvest stage metrics from the `app.metrics` log
    # stream into the in-memory registry + traces. Non-invasive (rule #10).
    from app.observability.ingest import install as install_metrics_ingest
    from app.observability.registry import registry
    from app.observability.tracing import collector

    if settings.observability.enabled:
        install_metrics_ingest(registry, collector)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=lifespan,
        debug=settings.debug,
    )
    # Stash settings so lifespan and handlers read a single, consistent object.
    app.state.settings = settings

    # Middleware (added inner→outer; last added is outermost). RequestContext is
    # outermost so correlation ids + metrics wrap every request (rule #1); the
    # security headers wrap handler responses; CORS is deny-by-default (only added
    # when an explicit origin allowlist is configured — brief §21).
    from starlette.middleware.cors import CORSMiddleware

    from app.core.rate_limit import RateLimitMiddleware
    from app.core.security_middleware import SecurityHeadersMiddleware

    app.add_middleware(SecurityHeadersMiddleware, settings=settings.security)
    if settings.security.cors_origins():
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.security.cors_origins(),
            allow_credentials=settings.security.cors_allow_credentials,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    app.add_middleware(RateLimitMiddleware, settings=settings.security)
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    # Operational endpoints at root; product API under the configurable prefix.
    app.include_router(system_router)
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)

    return app


# ASGI entrypoint for `uvicorn app.main:app`.
app = create_app()
