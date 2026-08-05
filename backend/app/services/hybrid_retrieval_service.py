"""HybridRetrievalService — the retrieval orchestrator (brief §1, §9).

    query → embed → dense leg ‖ sparse leg (governed in-query) → RRF → validate
          → ranked candidate set

Design decisions worth stating:

* **Legs run sequentially, not concurrently.** A single SQLAlchemy `AsyncSession`
  is not concurrency-safe, so issuing both vector queries on it at once would be
  a latency win bought with a correctness bug. With HNSW each leg is single-digit
  ms, so the sequential path stays well inside the retrieval budget (brief §19).
  True parallelism needs two connections — a documented future optimization.

* **Governance is never degraded.** A failed *leg* (DB timeout, index error)
  degrades to the other leg (brief §20). A failed *governance* check fails
  closed. Since governance is a `WHERE` clause inside each leg (docs/04 §3.2),
  there is no separate governance step to "skip".

* **Query embedding is measured separately.** It is model-bound (~120ms,
  docs/05 §7) and upstream of the DB budget; the 150ms retrieval budget covers
  the search + fusion + validation stages.
"""

from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

if TYPE_CHECKING:
    from redis.asyncio import Redis

from app.core.config import Settings
from app.core.logging import get_logger
from app.embedding.provider import EmbeddingProvider
from app.repositories.retrieval import RetrievalRepository
from app.retrieval import metrics
from app.retrieval.errors import BothLegsFailedError, InvalidRetrievalRequestError
from app.retrieval.types import (
    Hit,
    LegOutcome,
    RetrievalCandidate,
    RetrievalFilterSpec,
    RetrievalLeg,
    RetrievalRequest,
    RetrievalResult,
)
from app.services.candidate_validation_service import CandidateValidationService
from app.services.dense_retrieval_service import DenseRetrievalService
from app.services.governance_filter_service import GovernanceFilterService
from app.services.metadata_filter_service import MetadataFilterService
from app.services.retrieval_cache import CachedCandidate, RetrievalCache
from app.services.rrf_service import RRFService
from app.services.sparse_retrieval_service import SparseRetrievalService

_logger = get_logger(__name__)


class HybridRetrievalService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        settings: Settings,
        provider: EmbeddingProvider,
        redis: Redis | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._provider = provider
        self._governance = GovernanceFilterService()
        self._metadata = MetadataFilterService()
        self._dense = DenseRetrievalService(session)
        self._sparse = SparseRetrievalService(session)
        self._rrf = RRFService()
        self._validator = CandidateValidationService()
        self._retrieval_repo = RetrievalRepository(session)
        self._cache = RetrievalCache(settings.retrieval, redis=redis)

    async def retrieve(
        self, request: RetrievalRequest, *, bypass_multi_step: bool = False
    ) -> RetrievalResult:
        if not request.query.strip():
            raise InvalidRetrievalRequestError("query must not be empty.")

        from app.services.multi_step_retrieval_service import MultiStepRetrievalService
        from app.services.retrieval_planner_service import RetrievalPlannerService

        planner = RetrievalPlannerService()
        plan = planner.plan(request.query)

        # Apply temporal validity filtering to override request.as_of
        if plan.temporal_range:
            import dataclasses
            from datetime import UTC, datetime

            try:
                target_year = int(plan.temporal_range[0])
                request = dataclasses.replace(
                    request, as_of=datetime(target_year, 6, 1, tzinfo=UTC)
                )
            except ValueError:
                pass

        if not bypass_multi_step and plan.use_multi_step:
            multi_svc = MultiStepRetrievalService(self)
            return await multi_svc.retrieve_multi_step(request, plan)

        started = time.perf_counter()
        spec = self._governance.resolve(request)
        applied_filters, reserved = self._metadata.describe(request.filters)
        cfg = self._resolve_config(request)

        # Apply planner-driven chunk limits
        if not request.candidate_limit:
            cfg["candidate_limit"] = plan.chunk_limit
        _logger.info(
            "query received",
            extra={
                "institution_id": str(spec.institution_id),
                "query_length": len(request.query),
                "filters_applied": list(applied_filters),
            },
        )

        # --- cache (governance is re-validated live on hit) ---
        cache_key = self._cache_key(request, spec, cfg)
        if self._settings.retrieval.cache_enabled:
            cached = await self._cache.get(cache_key)
            if cached is not None:
                return await self._from_cache(
                    cached, spec, cfg, applied_filters, reserved, request, started, plan
                )

        # --- embed the query once (dense + sparse) ---
        embedded = await self._provider.embed_batch([request.query])
        query = embedded[0]

        # --- retrieval legs (sequential, governed in-query) ---
        from app.admin.repository import AdminRepository
        from app.admin.services import FeatureFlagService

        repo = AdminRepository(self._session)
        flag_svc = FeatureFlagService(repo, None, spec.institution_id)  # type: ignore
        hybrid_enabled = await flag_svc.is_enabled("hybrid_retrieval")

        dense_outcome, dense_hits = await self._run_dense(query.dense, spec, cfg)
        _logger.info("dense retrieval complete", extra={"hits": dense_outcome.hit_count})

        if hybrid_enabled:
            sparse_outcome, sparse_hits = await self._run_sparse(query.sparse, spec, cfg)
            _logger.info("sparse retrieval complete", extra={"hits": sparse_outcome.hit_count})
        else:
            sparse_outcome = LegOutcome(RetrievalLeg.SPARSE, True, 0, 0)
            sparse_hits = []
            _logger.info("sparse retrieval skipped due to hybrid_retrieval feature flag disabled")

        if not dense_outcome.succeeded and not sparse_outcome.succeeded:
            raise BothLegsFailedError("Both dense and sparse retrieval failed.")
        degraded = not (dense_outcome.succeeded and sparse_outcome.succeeded)

        # --- fusion ---
        fusion_start = time.perf_counter()
        fused = self._rrf.fuse(
            dense_hits,
            sparse_hits,
            k=cfg["rrf_k"],
            dense_weight=plan.dense_weight,
            sparse_weight=plan.sparse_weight,
        )
        fusion_ms = _ms(fusion_start)
        _logger.info("rrf complete", extra={"fused": len(fused)})

        # --- governance re-validation + candidate validation ---
        valid, dropped, validation_ms = await self._validate(
            fused, spec, cfg["candidate_limit"], applied_filters
        )
        _logger.info("candidate validation complete", extra={"kept": len(valid)})

        # --- evidence graph expansion ---
        if plan.graph_expansion_enabled:
            from app.services.evidence_graph_service import EvidenceGraphService

            graph_svc = EvidenceGraphService(self._session)
            valid = await graph_svc.expand_candidates(valid, limit=cfg["candidate_limit"])

        # --- deterministic retrieval analyzer ---
        from app.services.retrieval_analyzer_service import RetrievalAnalyzerService
        analyzer = RetrievalAnalyzerService(self._session)
        valid = await analyzer.analyze_and_retrieve_missing(
            valid, request.query, spec.institution_id, spec.as_of
        )

        # --- post-expansion governance validation ---
        valid, post_dropped, post_val_ms = await self._validate(
            valid, spec, cfg["candidate_limit"], applied_filters
        )
        validation_ms += post_val_ms
        dropped.extend(post_dropped)

        if self._settings.retrieval.cache_enabled:
            await self._cache.set(cache_key, valid)

        total_ms = _ms(started)
        result = RetrievalResult(
            candidates=valid,
            dense=dense_outcome,
            sparse=sparse_outcome,
            total_duration_ms=total_ms,
            fusion_duration_ms=fusion_ms,
            validation_duration_ms=validation_ms,
            dropped_count=len(dropped),
            degraded=degraded,
            cache_hit=False,
            query=request.query,
            reserved_filters_ignored=reserved,
            dense_debug=[(str(h.chunk.id), h.score, h.rank) for h in dense_hits],
            sparse_debug=[(str(h.chunk.id), h.score, h.rank) for h in sparse_hits],
            dropped_debug=[(d.chunk_id, d.reason) for d in dropped],
            query_plan=plan,
        )
        self._emit_metrics(result, dense_hits, sparse_hits)
        _logger.info(
            "retrieval complete",
            extra={
                "candidates": len(valid),
                "total_latency_ms": total_ms,
                "degraded": degraded,
            },
        )
        return result

    # --- legs ---------------------------------------------------------------

    async def _run_dense(
        self, query_vector: list[float], spec: RetrievalFilterSpec, cfg: dict
    ) -> tuple[LegOutcome, list[Hit]]:
        started = time.perf_counter()
        try:
            hits = await asyncio.wait_for(
                self._dense.retrieve(
                    query_vector, spec, top_k=cfg["dense_top_k"], threshold=cfg["threshold"]
                ),
                timeout=self._settings.retrieval.leg_timeout_ms / 1000,
            )
            return (
                LegOutcome(RetrievalLeg.DENSE, True, len(hits), _ms(started)),
                hits,
            )
        except (TimeoutError, Exception) as exc:  # noqa: BLE001 - degrade, don't crash
            _logger.warning("dense retrieval leg failed", exc_info=True)
            reason = "timeout" if isinstance(exc, TimeoutError) else type(exc).__name__
            return LegOutcome(RetrievalLeg.DENSE, False, 0, _ms(started), reason), []

    async def _run_sparse(
        self, query_sparse: dict[int, float], spec: RetrievalFilterSpec, cfg: dict
    ) -> tuple[LegOutcome, list[Hit]]:
        started = time.perf_counter()
        try:
            hits = await asyncio.wait_for(
                self._sparse.retrieve(query_sparse, spec, top_k=cfg["sparse_top_k"]),
                timeout=self._settings.retrieval.leg_timeout_ms / 1000,
            )
            return (
                LegOutcome(RetrievalLeg.SPARSE, True, len(hits), _ms(started)),
                hits,
            )
        except (TimeoutError, Exception) as exc:  # noqa: BLE001 - degrade, don't crash
            _logger.warning("sparse retrieval leg failed", exc_info=True)
            reason = "timeout" if isinstance(exc, TimeoutError) else type(exc).__name__
            return LegOutcome(RetrievalLeg.SPARSE, False, 0, _ms(started), reason), []

    # --- validation ---------------------------------------------------------

    async def _validate(
        self,
        fused: list[RetrievalCandidate],
        spec: RetrievalFilterSpec,
        limit: int,
        applied_filters: dict,
    ) -> tuple[list[RetrievalCandidate], list, int]:
        started = time.perf_counter()
        governed = await self._retrieval_repo.load_governed([c.chunk.id for c in fused], spec)
        result = await self._validator.validate(
            fused, spec=spec, governed=governed, limit=limit, applied_filters=applied_filters
        )
        return result.valid, result.dropped, _ms(started)

    # --- cache --------------------------------------------------------------

    async def _from_cache(
        self,
        cached: list[CachedCandidate],
        spec: RetrievalFilterSpec,
        cfg: dict,
        applied_filters: dict,
        reserved: list[str],
        request: RetrievalRequest,
        started: float,
        plan: Any | None = None,
    ) -> RetrievalResult:
        import uuid

        governed = await self._retrieval_repo.load_governed(
            [uuid.UUID(c.chunk_id) for c in cached], spec
        )
        rebuilt = [
            RetrievalCandidate(
                chunk=governed[uuid.UUID(c.chunk_id)],
                rrf_score=c.rrf_score,
                final_rank=c.final_rank,
                dense_rank=c.dense_rank,
                dense_score=c.dense_score,
                sparse_rank=c.sparse_rank,
                sparse_score=c.sparse_score,
            )
            for c in cached
            if uuid.UUID(c.chunk_id) in governed
        ]
        result = await self._validator.validate(
            rebuilt,
            spec=spec,
            governed=governed,
            limit=cfg["candidate_limit"],
            applied_filters=applied_filters,
        )
        total_ms = _ms(started)
        outcome_dense = LegOutcome(RetrievalLeg.DENSE, True, 0, 0)
        outcome_sparse = LegOutcome(RetrievalLeg.SPARSE, True, 0, 0)
        retrieval_result = RetrievalResult(
            candidates=result.valid,
            dense=outcome_dense,
            sparse=outcome_sparse,
            total_duration_ms=total_ms,
            fusion_duration_ms=0,
            validation_duration_ms=total_ms,
            dropped_count=len(result.dropped),
            degraded=False,
            cache_hit=True,
            query=request.query,
            reserved_filters_ignored=reserved,
            query_plan=plan,
        )
        self._emit_metrics(retrieval_result, [], [])
        _logger.info(
            "retrieval complete (cache hit)",
            extra={"candidates": len(result.valid), "total_latency_ms": total_ms},
        )
        return retrieval_result

    # --- helpers ------------------------------------------------------------

    def _resolve_config(self, request: RetrievalRequest) -> dict:
        r = self._settings.retrieval
        return {
            "dense_top_k": request.dense_top_k or r.dense_top_k,
            "sparse_top_k": request.sparse_top_k or r.sparse_top_k,
            "rrf_k": request.rrf_k or r.rrf_k,
            "candidate_limit": request.candidate_limit or r.rerank_top_n,
            "threshold": (
                request.similarity_threshold
                if request.similarity_threshold is not None
                else r.similarity_threshold
            ),
        }

    def _cache_key(self, request: RetrievalRequest, spec: RetrievalFilterSpec, cfg: dict) -> str:
        return RetrievalCache.fingerprint(
            request,
            spec,
            model=self._provider.name,
            model_version=self._provider.version,
            candidate_limit=cfg["candidate_limit"],
            dense_top_k=cfg["dense_top_k"],
            sparse_top_k=cfg["sparse_top_k"],
            rrf_k=cfg["rrf_k"],
            threshold=cfg["threshold"],
        )

    def _emit_metrics(
        self, result: RetrievalResult, dense_hits: list[Hit], sparse_hits: list[Hit]
    ) -> None:
        metrics.record_retrieval_metrics(
            dense_latency_ms=result.dense.duration_ms,
            sparse_latency_ms=result.sparse.duration_ms,
            fusion_ms=result.fusion_duration_ms,
            validation_ms=result.validation_duration_ms,
            total_ms=result.total_duration_ms,
            candidate_count=len(result.candidates),
            dense_hits=len(dense_hits),
            sparse_hits=len(sparse_hits),
            dropped=result.dropped_count,
            degraded=result.degraded,
            cache_hit=result.cache_hit,
            over_budget=result.total_duration_ms
            > self._settings.retrieval.max_retrieval_latency_ms,
        )


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)
