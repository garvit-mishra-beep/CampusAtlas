"""ContextAssemblyService — the assembly orchestrator (brief §14).

    Reranked evidence
        → validate → parent/child expansion → rule/exception grouping
        → table/list reconstruction → dedup → lossless compression
        → token budget → citation validation → ordering → Context Package

Guarantees, each mapped to a non-negotiable rule:

* **Evidence is never modified** (rules #1–#3). Blocks wrap chunks; the only new
  text is a deterministic re-render of verbatim `structured_content` (tables/lists)
  or a verbatim concatenation (opt-in merge).
* **Every citation survives** (rule #4). `CitationValidationService` fails closed
  if any surviving block lost a citation identifier.
* **Governance stays intact** (rule #5). Validation and every expansion read
  through the governed query; nothing superseded/foreign is ever added.
* **Rule–exception pairs never separate** (rule #6). Grouped, then kept/ordered
  as a unit through budget and ordering.
* **No blind truncation** (rule #8). The budget drops whole groups by priority,
  keeping the most-critical group even if it alone exceeds the soft budget.
* **Deterministic & explainable** (rules #9, #10). Every stage records decisions;
  the same request yields the same package.

An *empty* rerank result yields a valid `sufficient=False` package (Phase 8
short-circuits). Evidence that cannot be validly assembled fails closed.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

if TYPE_CHECKING:
    from redis.asyncio import Redis

from app.context import metrics
from app.context.citation import build_citation
from app.context.confidence import context_confidence
from app.context.errors import EvidenceValidationError
from app.context.tokens import count_tokens
from app.context.types import (
    AssemblyDecision,
    AssemblyTimings,
    ContextConfig,
    ContextPackage,
    ContextRequest,
    EvidenceBlock,
    OrderingStrategy,
    ValidatedEvidence,
)
from app.core.config import Settings
from app.core.logging import get_logger
from app.embedding.provider import EmbeddingProvider
from app.repositories.assembly import AssemblyRepository
from app.repositories.context import ContextRepository
from app.reranking.provider import CrossEncoderProvider
from app.reranking.types import RerankResult
from app.services.citation_validation_service import CitationValidationService
from app.services.compression_service import CompressionService
from app.services.deduplication_service import DeduplicationService
from app.services.evidence_validation_service import EvidenceValidationService
from app.services.governance_filter_service import GovernanceFilterService
from app.services.hybrid_reranking_service import HybridRerankingService
from app.services.list_reconstruction_service import ListReconstructionService
from app.services.ordering_service import OrderingService
from app.services.parent_expansion_service import ParentExpansionService
from app.services.rule_exception_service import RuleExceptionService
from app.services.table_reconstruction_service import TableReconstructionService
from app.services.token_budget_service import TokenBudgetService

_logger = get_logger(__name__)


class ContextAssemblyService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        settings: Settings,
        embedding_provider: EmbeddingProvider,
        reranker_provider: CrossEncoderProvider,
        redis: Redis | None = None,
    ) -> None:
        self._settings = settings
        self._reranking = HybridRerankingService(
            session,
            settings=settings,
            embedding_provider=embedding_provider,
            reranker_provider=reranker_provider,
            redis=redis,
        )
        self._governance = GovernanceFilterService()
        self._assembly_repo = AssemblyRepository(session)
        self._context_repo = ContextRepository(session)
        self._validation = EvidenceValidationService()
        self._expansion = ParentExpansionService(self._assembly_repo)
        self._rule_exception = RuleExceptionService()
        self._tables = TableReconstructionService()
        self._lists = ListReconstructionService()
        self._dedup = DeduplicationService()
        self._compression = CompressionService()
        self._budget = TokenBudgetService()
        self._citation = CitationValidationService()
        self._ordering = OrderingService()

    async def build(self, request: ContextRequest) -> ContextPackage:
        started = time.perf_counter()
        rerank = await self._reranking.rerank(request.rerank)
        plan = rerank.retrieval.query_plan
        cfg = self._resolve_config(request, plan)

        if not rerank.candidates:
            return self._empty_package(request, rerank, cfg, started)

        timings = AssemblyTimings()
        trace: list[AssemblyDecision] = []
        spec = self._governance.resolve(request.rerank.retrieval)

        # 1. evidence validation (governance + citation + integrity, live).
        v_start = time.perf_counter()
        governed = await self._assembly_repo.load_governed(
            [c.chunk.id for c in rerank.candidates], spec
        )
        validated, v_decisions = self._validation.validate(rerank.candidates, governed=governed)
        trace.extend(v_decisions)
        timings.validation_ms = _ms(v_start)
        retrieved_count = len(validated)
        if not validated:
            raise EvidenceValidationError("no evidence survived validation")

        # 2. parent/child expansion.
        e_start = time.perf_counter()
        expanded: list[ValidatedEvidence] = []
        if cfg.expansion_enabled:
            expanded, e_decisions = await self._expansion.expand(
                validated,
                spec=spec,
                expansion_depth=cfg.expansion_depth,
                max_parents=cfg.max_parent_expansion,
                max_children=cfg.max_child_expansion,
            )
            trace.extend(e_decisions)
        timings.expansion_ms = _ms(e_start)

        blocks = await self._build_blocks(validated + expanded)

        # 3. rule/exception grouping.
        trace.extend(self._rule_exception.group(blocks))

        # 4. table + list reconstruction.
        r_start = time.perf_counter()
        blocks, tables_n, t_dec = self._tables.reconstruct(blocks, max_tables=cfg.max_tables)
        blocks, lists_n, l_dec = self._lists.reconstruct(blocks, max_lists=cfg.max_lists)
        trace.extend(t_dec)
        trace.extend(l_dec)
        timings.reconstruction_ms = _ms(r_start)

        # 5. deduplication.
        removed_count = 0
        if cfg.dedup_enabled:
            d_start = time.perf_counter()
            blocks, d_dec = self._dedup.deduplicate(blocks)
            removed_count = len(d_dec)
            trace.extend(d_dec)
            timings.dedup_ms = _ms(d_start)

        # 6. lossless compression.
        compressed_count = 0
        if cfg.compression_enabled:
            c_start = time.perf_counter()
            blocks, compressed_count, c_dec = self._compression.compress(
                blocks, merge_adjacent=cfg.merge_adjacent
            )
            trace.extend(c_dec)
            timings.compression_ms = _ms(c_start)

        # 7. token budget.
        b_start = time.perf_counter()
        kept, dropped, token_total, over_budget, b_dec = self._budget.fit(
            blocks, budget=cfg.max_tokens
        )
        trace.extend(b_dec)
        timings.budget_ms = _ms(b_start)

        # 8. citation validation (fail closed).
        trace.extend(self._citation.validate(kept))

        # 9. ordering.
        o_start = time.perf_counter()
        ordered, o_dec = self._ordering.order(kept, cfg.ordering_strategy)
        trace.extend(o_dec)
        timings.ordering_ms = _ms(o_start)

        coverage = _coverage(ordered)
        confidence = context_confidence(ordered, coverage=coverage)
        timings.total_ms = _ms(started)

        package = ContextPackage(
            query=request.query,
            blocks=ordered,
            token_count=token_total,
            token_budget=cfg.max_tokens,
            confidence=confidence,
            sufficient=bool(ordered),
            trace=trace,
            timings=timings,
            rerank=rerank,
            retrieved_count=retrieved_count,
            expanded_count=len(expanded),
            removed_count=removed_count,
            compressed_count=compressed_count,
            tables_reconstructed=tables_n,
            lists_reconstructed=lists_n,
            dropped_over_budget=len(dropped),
            over_budget=over_budget,
        )
        self._emit_metrics(package)
        _logger.info(
            "context assembled",
            extra={
                "blocks": len(ordered),
                "tokens": token_total,
                "confidence": round(confidence, 3),
                "total_ms": timings.total_ms,
            },
        )
        return package

    # --- helpers ------------------------------------------------------------

    async def _build_blocks(self, evidence: list[ValidatedEvidence]) -> list[EvidenceBlock]:
        version_ids = list({e.chunk.document_version_id for e in evidence})
        enrich = await self._context_repo.load_version_citations(version_ids)
        blocks: list[EvidenceBlock] = []
        for item in evidence:
            title, version_number = enrich.get(item.chunk.document_version_id, (None, None))
            citation = build_citation(
                item.chunk, document_title=title, version_number=version_number
            )
            blocks.append(
                EvidenceBlock(
                    chunk=item.chunk,
                    citations=[citation],
                    role=item.chunk.chunk_type,
                    rerank_rank=item.rerank_rank,
                    cross_encoder_score=item.cross_encoder_score,
                    token_count=count_tokens(item.chunk.content),
                    origin=item.origin,
                )
            )
        return blocks

    def _empty_package(
        self,
        request: ContextRequest,
        rerank: RerankResult,
        cfg: ContextConfig,
        started: float,
    ) -> ContextPackage:
        package = ContextPackage(
            query=request.query,
            blocks=[],
            token_count=0,
            token_budget=cfg.max_tokens,
            confidence=0.0,
            sufficient=False,
            trace=[
                AssemblyDecision(
                    stage="validation",
                    action="no_evidence",
                    detail="retrieval/reranking returned no candidates",
                )
            ],
            timings=AssemblyTimings(total_ms=_ms(started)),
            rerank=rerank,
        )
        self._emit_metrics(package)
        return package

    def _resolve_config(self, request: ContextRequest, plan: Any | None = None) -> ContextConfig:
        c = self._settings.context
        raw = (request.ordering_strategy or c.ordering_strategy).lower()
        strategy = (
            OrderingStrategy.DOCUMENT
            if raw == OrderingStrategy.DOCUMENT.value
            else OrderingStrategy.RERANK
        )
        
        max_tokens = request.token_budget
        if not max_tokens and plan and hasattr(plan, "context_token_budget") and plan.context_token_budget:
            max_tokens = plan.context_token_budget
        if not max_tokens:
            max_tokens = c.max_tokens

        expansion_enabled = c.expansion_enabled
        expansion_depth = c.expansion_depth
        max_parents = c.max_parent_expansion
        max_children = c.max_child_expansion

        if plan and hasattr(plan, "expansion_strategy") and plan.expansion_strategy:
            strategy_dict = plan.expansion_strategy
            depth = strategy_dict.get("depth", expansion_depth)
            expansion_enabled = depth > 0
            expansion_depth = depth
            max_parents = strategy_dict.get("max_parents", max_parents)
            max_children = strategy_dict.get("max_children", max_children)

        return ContextConfig(
            max_tokens=max_tokens,
            expansion_enabled=expansion_enabled,
            expansion_depth=expansion_depth,
            max_parent_expansion=max_parents,
            max_child_expansion=max_children,
            dedup_enabled=c.dedup_enabled,
            compression_enabled=c.compression_enabled,
            merge_adjacent=c.merge_adjacent,
            max_tables=c.max_tables,
            max_lists=c.max_lists,
            ordering_strategy=strategy,
        )

    def _emit_metrics(self, package: ContextPackage) -> None:
        metrics.record_context_metrics(
            sufficient=package.sufficient,
            retrieved_count=package.retrieved_count,
            expanded_count=package.expanded_count,
            removed_count=package.removed_count,
            compressed_count=package.compressed_count,
            tables_reconstructed=package.tables_reconstructed,
            lists_reconstructed=package.lists_reconstructed,
            dropped_over_budget=package.dropped_over_budget,
            final_block_count=len(package.blocks),
            token_count=package.token_count,
            token_budget=package.token_budget,
            citation_coverage=package.citation_coverage,
            confidence=package.confidence,
            total_ms=package.timings.total_ms,
            over_budget=package.over_budget,
        )


def _coverage(blocks: list[EvidenceBlock]) -> float:
    if not blocks:
        return 1.0
    complete = sum(1 for b in blocks if b.citation.is_complete())
    return complete / len(blocks)


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)
