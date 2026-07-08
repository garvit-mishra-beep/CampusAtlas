"""CampusAtlas V1 backend.

Wires the FastAPI app with all routers. /auth/login and /health are
the only public endpoints — everything else requires a valid JWT.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app.api.admin.router import router as admin_router
from app.api.auth import router as auth_router
from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.query import router as query_router
from app.core.config import settings
from app.core.logging_ import setup_structured_logging
from app.core.metrics import application_info, generate_latest, CONTENT_TYPE_LATEST
from app.middleware.logging_middleware import RequestLoggingMiddleware
from app.middleware.security_middleware import RequestSizeLimitMiddleware, SecurityHeadersMiddleware

# Configure structured JSON logging at startup
setup_structured_logging()

app = FastAPI(
    title="CampusAtlas",
    version="1.0.0",
    description="Administrative Brain — grounded answers to university policy questions.",
)

# CORS
origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security middleware (applied before request logging)
app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

# Request logging & metrics middleware (applied after security checks)
app.add_middleware(RequestLoggingMiddleware)

# Set application info metric
import sys as _sys
application_info.labels(version="1.0.0", python_version=_sys.version.split()[0]).set(1)

# Routers
app.include_router(health_router, tags=["health"])
app.include_router(auth_router, tags=["auth"])
app.include_router(admin_router, tags=["admin"])
app.include_router(query_router, tags=["query"])

# Legacy /documents/upload endpoint — now authenticated (requires JWT).
# Kept for backward compatibility with existing ingest workers.
app.include_router(documents_router, prefix="/documents", tags=["documents-legacy"])


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    data = generate_latest()
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)


@app.on_event("startup")
async def on_startup() -> None:
    """Best-effort bootstrap admin creation. Skipped silently if no hash set."""
    try:
        from app.core.auth import ensure_bootstrap_admin
        from app.db.session import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            await ensure_bootstrap_admin(db)
    except Exception:
        import logging
        logging.getLogger(__name__).warning(
            "Bootstrap admin check skipped (DB not reachable?)", exc_info=True
        )
