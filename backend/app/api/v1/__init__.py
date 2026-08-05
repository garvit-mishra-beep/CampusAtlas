"""Versioned product API (`/api/v1`).

docs/02_TRD.md §6 (Versioning). Phase 2 adds the document-governance surface
(documents, versions, audit-log). Retrieval/query endpoints arrive in later
phases.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.audit import router as audit_router
from app.api.v1.chat import router as chat_router
from app.api.v1.context import router as context_router
from app.api.v1.documents import router as documents_router
from app.api.v1.evaluation import router as evaluation_router
from app.api.v1.learn import router as learn_router
from app.api.v1.observability import router as observability_router
from app.api.v1.reranking import router as reranking_router
from app.api.v1.retrieval import router as retrieval_router
from app.api.v1.uploads import router as uploads_router

api_v1_router = APIRouter()
api_v1_router.include_router(documents_router)
api_v1_router.include_router(uploads_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(retrieval_router)
api_v1_router.include_router(reranking_router)
api_v1_router.include_router(context_router)
api_v1_router.include_router(chat_router)
api_v1_router.include_router(evaluation_router)
api_v1_router.include_router(observability_router)
api_v1_router.include_router(admin_router)
api_v1_router.include_router(learn_router)
