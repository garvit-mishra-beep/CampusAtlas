"""Admin router — mounts all admin sub-routers with role guard."""

from fastapi import APIRouter, Depends

from app.api.admin.endpoints import router as crud_router
from app.api.admin.system import router as system_router
from app.core.auth import require_role

router = APIRouter(tags=["admin"])

# Admin CRUD endpoints (documents, corpus stats)
router.include_router(
    crud_router,
    prefix="/admin",
    dependencies=[Depends(require_role("admin"))],
)

# Admin system endpoints (health, metrics, alerts)
router.include_router(
    system_router,
    prefix="/admin",
    dependencies=[Depends(require_role("admin"))],
)
