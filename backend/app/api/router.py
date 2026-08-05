"""Top-level API router assembly.

Exposes the operational (unversioned) router and the versioned product router
separately. Mounting — including applying the configurable `/api/v1` prefix — is
done in `create_app()` where settings are already resolved, so importing this
module has no dependency on the environment being configured.
"""

from __future__ import annotations

from app.api.system import router as system_router
from app.api.v1 import api_v1_router

__all__ = ["system_router", "api_v1_router"]
