"""Response schemas for the operational endpoints.

Explicit Pydantic response models (rather than bare dicts) so the OpenAPI
contract is precise from day one — API-First Design, docs/02 §3 principle 8.
"""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str  # "ok"


class ComponentStatus(BaseModel):
    database: bool
    redis: bool
    storage: bool
    queue: bool


class ReadinessResponse(BaseModel):
    status: str  # "ready" | "not_ready"
    components: ComponentStatus


class VersionResponse(BaseModel):
    name: str
    version: str
    environment: str
