"""API layer: FastAPI routers.

Routers are thin (docs/03 §3, §5) — they validate input, delegate to services,
and format responses. Phase 1 exposes only operational endpoints (health /
ready / version); the `/api/v1` product surface (docs/03 §10) is reserved but
empty until later phases add documents, query, and audit-log endpoints.
"""
