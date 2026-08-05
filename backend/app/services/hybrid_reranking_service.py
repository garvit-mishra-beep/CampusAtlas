"""HybridRerankingService — the reranking orchestrator (brief §10).

    Hybrid Retrieval → validated candidates
          → prepare → batch inference → calibrate → suppress duplicates
          → diversity → validate → final reranked evidence

Design guarantees, each mapped to a non-negotiable rule:

* **Only reorders retrieved candidates** (rule #1, #2). The candidate set comes
  entirely from `HybridRetrievalService`; the reranker adds nothing.
* **Never bypasses governance** (rule #3). Survivors are re-validated against live
  `document_versions` after reranking; a candidate that lost governance is dropped.
* **Never modifies evidence / citations** (rule #4, #5). Validation swaps in the
  freshly loaded governed chunk; nothing is rewritten.
* **Always falls back** (rule #6). If reranking is disabled, finds no candidates,
  or the model is unavailable / times out / errors, the validated Hybrid ordering
  is returned unchanged. Only a governance-integrity violation fails closed.
* **Fully explainable** (rule #7). Every candidate carries its before/after ranks,
  calibrated score, confidence, and a reason.
"""

from __future__ import annotations

import time
import uuid
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

if TYPE_CHECKING:
    from redis.asyncio import Redis

from app.core.config import Settings
from app.core.logging import get_logger
from app.embedding.provider import EmbeddingProvider
from app.repositories.inference import InferenceRepository
from app.repositories.model import ModelRepository
from app.repositories.reranking import RerankingRepository
from app.reranking import metrics
from app.reranking.errors import (
    BatchInferenceError,
    ModelUnavailableError,
    RerankTimeoutError,
)
from app.reranking.preparation import build_passage
from app.reranking.provider import CrossEncoderProvider
from app.reranking.types import (
    PreparedCandidate,
    RerankCandidate,
    RerankConfig,
    RerankRequest,
    RerankResult,
    RerankTimings,
)
from app.retrieval.types import RetrievalResult
from app.services.batch_inference_service import BatchInferenceService
from app.services.cross_encoder_service import CrossEncoderService
from app.services.diversity_service import DiversityService
from app.services.duplicate_suppression_service import DuplicateSuppressionService
from app.services.governance_filter_service import GovernanceFilterService
from app.services.hybrid_retrieval_service import HybridRetrievalService
from app.services.rerank_validation_service import RerankValidationService
from app.services.score_calibration_service import ScoreCalibrationService

_logger = get_logger(__name__)

# Recoverable failures: reranking degrades to the Hybrid ordering (rule #6).
# `RerankValidationError` is deliberately NOT here — a governance/citation
# integrity failure fails closed and must never fall back into serving.
_RECOVERABLE = (ModelUnavailableError, RerankTimeoutError, BatchInferenceError)


class HybridRerankingService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        settings: Settings,
        embedding_provider: EmbeddingProvider,
        reranker_provider: CrossEncoderProvider,
        redis: Redis | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._retrieval = HybridRetrievalService(
            session, settings=settings, provider=embedding_provider, redis=redis
        )
        self._repo = RerankingRepository(session)
        self._governance = GovernanceFilterService()
        self._cross_encoder = CrossEncoderService(
            BatchInferenceService(InferenceRepository(reranker_provider))
        )
        self._calibration = ScoreCalibrationService()
        self._dedup = DuplicateSuppressionService()
        self._diversity = DiversityService()
        self._validator = RerankValidationService()
        self._model = ModelRepository(reranker_provider)

    async def warmup(self) -> None:
        """Warm the model so the first query does not pay cold start (brief §17)."""
        await self._model.warmup()

    async def rerank(self, request: RerankRequest) -> RerankResult:
        started = time.perf_counter()
        retrieval = await self._retrieval.retrieve(request.retrieval)
        cfg = self._resolve_config(request)

        spec = self._governance.resolve(request.retrieval)
        from app.admin.repository import AdminRepository
        from app.admin.services import FeatureFlagService

        repo = AdminRepository(self._session)
        flag_svc = FeatureFlagService(repo, None, spec.institution_id)  # type: ignore
        cross_encoder_enabled = await flag_svc.is_enabled("cross_encoder")

        if not self._settings.reranking.enabled or not cross_encoder_enabled:
            return self._fallback(retrieval, "reranking_disabled", cfg, started)
        if not retrieval.candidates:
            return self._fallback(retrieval, "no_candidates", cfg, started)

        try:
            return await self._rerank(request, retrieval, cfg, started)
        except _RECOVERABLE as exc:
            reason = type(exc).__name__
            _logger.warning("reranking failed; falling back to hybrid order", exc_info=True)
            return self._fallback(retrieval, reason, cfg, started)

    # --- the reranking path -------------------------------------------------

    async def _rerank(
        self,
        request: RerankRequest,
        retrieval: RetrievalResult,
        cfg: RerankConfig,
        started: float,
    ) -> RerankResult:
        timings = RerankTimings()
        
        max_candidates = cfg.max_candidates
        if retrieval.query_plan and hasattr(retrieval.query_plan, "rerank_candidate_count") and retrieval.query_plan.rerank_candidate_count:
            if request.max_candidates is None:
                max_candidates = retrieval.query_plan.rerank_candidate_count

        base = retrieval.candidates[:max_candidates]

        # 1. prepare candidates (title + heading + content).
        prep_start = time.perf_counter()
        titles = await self._repo.load_document_titles(list({c.chunk.document_id for c in base}))
        prepared = [
            PreparedCandidate(
                candidate=c,
                passage=build_passage(c.chunk, title=titles.get(c.chunk.document_id)),
            )
            for c in base
        ]
        timings.prepare_ms = _ms(prep_start)

        # 2. batch inference → raw scores.
        infer_start = time.perf_counter()
        raw = await self._cross_encoder.score(
            request.query,
            prepared,
            batch_size=cfg.batch_size,
            timeout_ms=cfg.timeout_ms,
            max_retries=cfg.max_retries,
        )
        timings.inference_ms = _ms(infer_start)

        # 3. calibrate raw logits → [0,1] score + confidence.
        cal_start = time.perf_counter()
        calibrated = self._calibration.calibrate(raw)
        reranked = [
            RerankCandidate(
                candidate=p.candidate,
                cross_encoder_score=score,
                confidence=conf,
                original_rank=p.candidate.final_rank,
                original_rrf_score=p.candidate.rrf_score,
            )
            for p, (score, conf) in zip(prepared, calibrated, strict=True)
        ]
        # Compute relationship-aware score for sorting
        from app.models.enums import LifecycleStatus
        def get_relationship_aware_score(r: RerankCandidate) -> float:
            score = r.cross_encoder_score
            
            # 1. Graph Entity extraction match boost
            plan = retrieval.query_plan
            if plan and plan.entities:
                e = plan.entities
                if e.department and r.chunk.department and e.department.lower() == r.chunk.department.lower():
                    score += 0.05
                if e.policy and r.chunk.content and e.policy.lower() in r.chunk.content.lower():
                    score += 0.05
            
            # 2. Graph expansion context relationship
            if r.candidate.reason and ("graph" in r.candidate.reason or "analyzer" in r.candidate.reason):
                score += 0.05
            
            # 3. Governance / Version Validity boost
            if hasattr(r.candidate, "governance") and r.candidate.governance:
                status = getattr(r.candidate.governance, "lifecycle_status", None)
                if status == LifecycleStatus.ACTIVE:
                    score += 0.1
            
            # 4. Citation Quality (clear headings present)
            if r.chunk.section_heading and r.chunk.heading_path:
                score += 0.05
                
            return score

        reranked.sort(key=lambda r: (-get_relationship_aware_score(r), str(r.chunk.id)))
        timings.calibration_ms = _ms(cal_start)

        # 4. duplicate suppression.
        duplicates_removed = 0
        if cfg.duplicate_suppression_enabled:
            dedup_start = time.perf_counter()
            reranked, removed = self._dedup.suppress(reranked)
            duplicates_removed = len(removed)
            timings.dedup_ms = _ms(dedup_start)

        # 5. diversity selection (or plain top-k truncation).
        div_start = time.perf_counter()
        top_k = cfg.top_k
        if retrieval.query_plan and hasattr(retrieval.query_plan, "chunk_limit") and retrieval.query_plan.chunk_limit:
            if request.top_k is None and self._settings.reranking.top_k == 5:
                top_k = retrieval.query_plan.chunk_limit

        if cfg.diversity_enabled:
            selected = self._diversity.diversify(
                reranked, lambda_=cfg.diversity_lambda, top_k=top_k
            )
        else:
            selected = reranked[:top_k]
        timings.diversity_ms = _ms(div_start)

        # 6. confidence threshold.
        below = [c for c in selected if c.confidence < cfg.min_confidence]
        selected = [c for c in selected if c.confidence >= cfg.min_confidence]

        # 7. post-rerank governance + citation validation. A dropped candidate
        # (governance changed) is fail-safe; a citation-integrity violation
        # raises RerankValidationError, which is NOT recoverable and never falls
        # back into serving (rule #3, #5).
        val_start = time.perf_counter()
        governed = await self._revalidate_governance(request, selected)
        selected, _dropped_gov = self._validator.validate(selected, governed=governed)
        timings.validation_ms = _ms(val_start)

        self._finalize(selected)
        timings.total_ms = _ms(started)

        result = RerankResult(
            candidates=selected,
            query=request.query,
            model=self._model.model_name,
            reranked=True,
            fallback_reason=None,
            timings=timings,
            retrieval=retrieval,
            duplicates_removed=duplicates_removed,
            dropped_below_confidence=len(below),
            over_budget=timings.total_ms > self._settings.reranking.max_latency_budget_ms,
        )
        self._emit_metrics(result, candidate_count=len(base))
        return result

    # --- fallback (rule #6) -------------------------------------------------

    def _fallback(
        self,
        retrieval: RetrievalResult,
        reason: str,
        cfg: RerankConfig,
        started: float,
    ) -> RerankResult:
        """Return the validated Hybrid ordering unchanged, marked as a fallback."""
        top_k = cfg.top_k
        if retrieval.query_plan and hasattr(retrieval.query_plan, "chunk_limit") and retrieval.query_plan.chunk_limit:
            top_k = retrieval.query_plan.chunk_limit

        candidates = [
            RerankCandidate(
                candidate=c,
                cross_encoder_score=0.0,
                confidence=0.0,
                original_rank=c.final_rank,
                original_rrf_score=c.rrf_score,
                final_rank=c.final_rank,
                rank_change=0,
                reason=f"reranking not applied (fallback: {reason})",
            )
            for c in retrieval.candidates[:top_k]
        ]
        timings = RerankTimings(total_ms=_ms(started))
        result = RerankResult(
            candidates=candidates,
            query=retrieval.query,
            model=self._settings.models.reranker_model,
            reranked=False,
            fallback_reason=reason,
            timings=timings,
            retrieval=retrieval,
        )
        self._emit_metrics(result, candidate_count=len(retrieval.candidates))
        return result

    # --- helpers ------------------------------------------------------------

    async def _revalidate_governance(
        self, request: RerankRequest, selected: list[RerankCandidate]
    ) -> dict[uuid.UUID, object]:
        if not selected:
            return {}
        spec = self._governance.resolve(request.retrieval)
        governed = await self._repo.load_governed([c.chunk.id for c in selected], spec)
        return dict(governed)

    @staticmethod
    def _finalize(selected: list[RerankCandidate]) -> None:
        for rank, candidate in enumerate(selected, start=1):
            candidate.final_rank = rank
            candidate.rank_change = candidate.original_rank - rank
            candidate.reason = _reason(candidate)

    def _resolve_config(self, request: RerankRequest) -> RerankConfig:
        r = self._settings.reranking
        return RerankConfig(
            max_candidates=request.max_candidates or r.max_candidates,
            top_k=request.top_k or r.top_k,
            batch_size=r.batch_size,
            timeout_ms=r.timeout_ms,
            max_retries=r.max_retries,
            min_confidence=(
                request.min_confidence if request.min_confidence is not None else r.min_confidence
            ),
            duplicate_suppression_enabled=r.duplicate_suppression_enabled,
            diversity_enabled=r.diversity_enabled,
            diversity_lambda=r.diversity_lambda,
        )

    def _emit_metrics(self, result: RerankResult, *, candidate_count: int) -> None:
        scores = [c.cross_encoder_score for c in result.candidates]
        metrics.record_reranking_metrics(
            model=result.model,
            reranked=result.reranked,
            fallback_reason=result.fallback_reason,
            candidate_count=candidate_count,
            final_count=len(result.candidates),
            duplicates_removed=result.duplicates_removed,
            dropped_below_confidence=result.dropped_below_confidence,
            promotions=result.promotions,
            demotions=result.demotions,
            average_score=(sum(scores) / len(scores)) if scores else 0.0,
            inference_ms=result.timings.inference_ms,
            total_ms=result.timings.total_ms,
            over_budget=result.over_budget,
        )


def _reason(candidate: RerankCandidate) -> str:
    base = (
        f"cross-encoder score={candidate.cross_encoder_score:.3f} "
        f"(confidence={candidate.confidence:.3f}); "
        f"rrf#{candidate.original_rank}→#{candidate.final_rank}"
    )
    if candidate.promoted:
        movement = f"promoted +{candidate.rank_change}"
    elif candidate.demoted:
        movement = f"demoted {candidate.rank_change}"
    else:
        movement = "rank unchanged"
    detail = base + f"; {movement}"
    if candidate.suppressed_duplicates:
        detail += f"; absorbed {len(candidate.suppressed_duplicates)} duplicate(s)"
    return detail


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)
