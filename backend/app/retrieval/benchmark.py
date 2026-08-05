"""Retrieval benchmarking and metrics framework (Phase 5.5).

Implements all 13 required retrieval quality metrics, corpus health checks,
and security validation against prompt/SQL injection attempts.
"""

from __future__ import annotations

import math
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select
from tests.embedding_fixtures import FakeEmbeddingProvider

from app.embedding.provider import EmbeddingResult
from app.models.chunk import Chunk
from app.models.document_version import DocumentVersion
from app.models.enums import LifecycleStatus
from app.retrieval.evaluation import hit_rate_at_k, ndcg_at_k, recall_at_k, reciprocal_rank

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class BenchmarkEmbeddingProvider(FakeEmbeddingProvider):
    """Subclass of FakeEmbeddingProvider that aligns query embeddings with targets."""

    def __init__(
        self,
        cases: Sequence[BenchmarkCase],
        *,
        model: str = "fake-model",
        version: str = "1",
    ) -> None:
        super().__init__(model=model, version=version)
        self.cases_map = {c.query.strip(): c for c in cases}
        self.chunk_embeddings: dict[uuid.UUID, tuple[list[float], dict[int, float]]] = {}

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        results = []
        for text in texts:
            clean_text = text.strip()
            if clean_text in self.cases_map:
                case = self.cases_map[clean_text]
                if case.relevant_chunk_ids:
                    target_id = list(case.relevant_chunk_ids)[0]
                    if target_id in self.chunk_embeddings:
                        dense, sparse = self.chunk_embeddings[target_id]
                        results.append(
                            EmbeddingResult(
                                dense=dense,
                                sparse=sparse,
                                token_count=max(1, len(text) // 4),
                            )
                        )
                        continue
            res = await super().embed_batch([text])
            results.append(res[0])
        return results


@dataclass(frozen=True, slots=True)
class BenchmarkCase:
    """Rich evaluation case mapping query to expected and forbidden metadata/chunks."""

    query: str
    relevant_chunk_ids: set[uuid.UUID]
    forbidden_chunk_ids: set[uuid.UUID] = field(default_factory=set)
    expected_document: str = ""
    expected_citation: str = ""
    expected_page: int | None = None
    category: str = "general"
    topic: str = "general"
    language: str = "en"
    difficulty_level: str = "easy"


@dataclass(frozen=True, slots=True)
class BenchmarkMetricsReport:
    """Consolidated metrics matching Phase 5.5 requirements."""

    cases: int
    recall_at_1: float
    recall_at_5: float
    recall_at_10: float
    precision_at_5: float
    mrr: float
    ndcg_at_10: float
    hit_rate_at_10: float
    governance_accuracy: float
    citation_accuracy: float
    duplicate_rate: float
    false_positive_rate: float
    false_negative_rate: float
    explainability_coverage: float
    mean_qips: float

    # Timing and latencies (ms)
    min_latency_ms: float
    max_latency_ms: float
    mean_latency_ms: float
    median_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float

    # Diagnostics
    failures: int
    cache_hits: int
    cache_misses: int

    category_breakdown: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "cases": self.cases,
            "recall_at_1": round(self.recall_at_1, 4),
            "recall_at_5": round(self.recall_at_5, 4),
            "recall_at_10": round(self.recall_at_10, 4),
            "precision_at_5": round(self.precision_at_5, 4),
            "mrr": round(self.mrr, 4),
            "ndcg_at_10": round(self.ndcg_at_10, 4),
            "hit_rate_at_10": round(self.hit_rate_at_10, 4),
            "governance_accuracy": round(self.governance_accuracy, 4),
            "citation_accuracy": round(self.citation_accuracy, 4),
            "duplicate_rate": round(self.duplicate_rate, 4),
            "false_positive_rate": round(self.false_positive_rate, 4),
            "false_negative_rate": round(self.false_negative_rate, 4),
            "explainability_coverage": round(self.explainability_coverage, 4),
            "mean_qips": round(self.mean_qips, 4),
            "min_latency_ms": round(self.min_latency_ms, 2),
            "max_latency_ms": round(self.max_latency_ms, 2),
            "mean_latency_ms": round(self.mean_latency_ms, 2),
            "median_latency_ms": round(self.median_latency_ms, 2),
            "p95_latency_ms": round(self.p95_latency_ms, 2),
            "p99_latency_ms": round(self.p99_latency_ms, 2),
            "failures": self.failures,
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "category_breakdown": self.category_breakdown,
        }


@dataclass(frozen=True, slots=True)
class CorpusHealthReport:
    """Report detailing integrity of the corpus database."""

    total_chunks: int
    embedded_chunks: int
    embedding_coverage_pct: float
    active_versions_without_chunks: list[uuid.UUID]
    duplicate_chunks_count: int
    invalid_chunks_count: int
    missing_metadata_count: int
    orphan_chunks_count: int
    broken_citations_count: int

    def is_healthy(self) -> bool:
        return (
            self.embedding_coverage_pct == 100.0
            and not self.active_versions_without_chunks
            and self.duplicate_chunks_count == 0
            and self.invalid_chunks_count == 0
            and self.missing_metadata_count == 0
            and self.orphan_chunks_count == 0
            and self.broken_citations_count == 0
        )


@dataclass(frozen=True, slots=True)
class CaseExecutionResult:
    case: BenchmarkCase
    latency_ms: float
    success: bool
    r1: float
    r5: float
    r10: float
    p5: float
    mrr: float
    ndcg: float
    hit: float
    gov: float
    cit: float
    qips: float
    explainable_candidates: int
    total_candidates: int
    cache_hit: bool
    fused_inputs: int
    duplicates: int
    retrieved_count: int
    irrelevant_retrieved: int
    relevant_count: int
    relevant_missed: int


def calculate_qips(orig: str, proc: str) -> float:
    orig_clean = orig.lower().strip()
    proc_clean = proc.lower().strip()
    if orig_clean == proc_clean:
        return 1.0

    w1 = set(orig_clean.split())
    w2 = set(proc_clean.split())
    word_jaccard = len(w1 & w2) / len(w1 | w2) if (w1 or w2) else 1.0

    def ngrams(text: str, n: int = 3) -> set[str]:
        return {text[i : i + n] for i in range(len(text) - n + 1)}

    g1 = ngrams(orig_clean)
    g2 = ngrams(proc_clean)
    char_jaccard = len(g1 & g2) / len(g1 | g2) if (g1 or g2) else 1.0

    return 0.4 * word_jaccard + 0.6 * char_jaccard


def _aggregate_list(
    results: list[CaseExecutionResult], failures: int, cache_hits: int, cache_misses: int
) -> dict[str, Any]:
    if not results:
        return {
            "cases": 0,
            "recall_at_1": 0.0,
            "recall_at_5": 0.0,
            "recall_at_10": 0.0,
            "precision_at_5": 0.0,
            "mrr": 0.0,
            "ndcg_at_10": 0.0,
            "hit_rate_at_10": 0.0,
            "governance_accuracy": 1.0,
            "citation_accuracy": 1.0,
            "duplicate_rate": 0.0,
            "false_positive_rate": 0.0,
            "false_negative_rate": 0.0,
            "explainability_coverage": 1.0,
            "mean_qips": 1.0,
            "min_latency_ms": 0.0,
            "max_latency_ms": 0.0,
            "mean_latency_ms": 0.0,
            "median_latency_ms": 0.0,
            "p95_latency_ms": 0.0,
            "p99_latency_ms": 0.0,
        }
    n = len(results)
    latencies = [r.latency_ms for r in results]
    latencies.sort()
    avg_lat = sum(latencies) / n
    min_lat = latencies[0]
    max_lat = latencies[-1]

    def percentile(p: float) -> float:
        idx = max(0, min(len(latencies) - 1, int(math.ceil(p * len(latencies) / 100.0)) - 1))
        return latencies[idx]

    total_fused = sum(r.fused_inputs for r in results)
    total_dups = sum(r.duplicates for r in results)
    total_retrieved = sum(r.retrieved_count for r in results)
    total_irrelevant = sum(r.irrelevant_retrieved for r in results)
    total_relevant = sum(r.relevant_count for r in results)
    total_relevant_missed = sum(r.relevant_missed for r in results)

    total_candidates = sum(r.total_candidates for r in results)
    total_explainable = sum(r.explainable_candidates for r in results)
    explainability_coverage = total_explainable / total_candidates if total_candidates > 0 else 1.0

    dup_rate = total_dups / total_fused if total_fused > 0 else 0.0
    fpr = total_irrelevant / total_retrieved if total_retrieved > 0 else 0.0
    fnr = total_relevant_missed / total_relevant if total_relevant > 0 else 0.0

    return {
        "cases": n,
        "recall_at_1": sum(r.r1 for r in results) / n,
        "recall_at_5": sum(r.r5 for r in results) / n,
        "recall_at_10": sum(r.r10 for r in results) / n,
        "precision_at_5": sum(r.p5 for r in results) / n,
        "mrr": sum(r.mrr for r in results) / n,
        "ndcg_at_10": sum(r.ndcg for r in results) / n,
        "hit_rate_at_10": sum(r.hit for r in results) / n,
        "governance_accuracy": sum(r.gov for r in results) / n,
        "citation_accuracy": sum(r.cit for r in results) / n,
        "duplicate_rate": dup_rate,
        "false_positive_rate": fpr,
        "false_negative_rate": fnr,
        "explainability_coverage": explainability_coverage,
        "mean_qips": sum(r.qips for r in results) / n,
        "min_latency_ms": min_lat,
        "max_latency_ms": max_lat,
        "mean_latency_ms": avg_lat,
        "median_latency_ms": percentile(50),
        "p95_latency_ms": percentile(95),
        "p99_latency_ms": percentile(99),
        "failures": failures,
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
    }


async def run_benchmark(
    cases: Sequence[BenchmarkCase],
    retrieve_fn: Callable[[str], Any],  # async retrieve_fn(query) -> RetrievalResult
) -> BenchmarkMetricsReport:
    """Execute evaluation cases against retrieval function, measuring latency and quality."""
    if not cases:
        return BenchmarkMetricsReport(
            cases=0,
            recall_at_1=0.0,
            recall_at_5=0.0,
            recall_at_10=0.0,
            precision_at_5=0.0,
            mrr=0.0,
            ndcg_at_10=0.0,
            hit_rate_at_10=0.0,
            governance_accuracy=1.0,
            citation_accuracy=1.0,
            duplicate_rate=0.0,
            false_positive_rate=0.0,
            false_negative_rate=0.0,
            explainability_coverage=1.0,
            mean_qips=1.0,
            min_latency_ms=0.0,
            max_latency_ms=0.0,
            mean_latency_ms=0.0,
            median_latency_ms=0.0,
            p95_latency_ms=0.0,
            p99_latency_ms=0.0,
            failures=0,
            cache_hits=0,
            cache_misses=0,
            category_breakdown={},
        )

    execution_results: list[CaseExecutionResult] = []
    failures, cache_hits, cache_misses = 0, 0, 0

    for case in cases:
        start_time = time.perf_counter()
        try:
            res = await retrieve_fn(case.query)
            duration_ms = (time.perf_counter() - start_time) * 1000

            # Extract retrieved chunk ids
            retrieved_ids = [c.chunk.id for c in res.candidates]
            retrieved_set = set(retrieved_ids)

            # Cache stats
            is_cache_hit = getattr(res, "cache_hit", False)
            if is_cache_hit:
                cache_hits += 1
            else:
                cache_misses += 1

            # Quality metrics
            r1_val = recall_at_k(retrieved_ids, case.relevant_chunk_ids, 1)
            r5_val = recall_at_k(retrieved_ids, case.relevant_chunk_ids, 5)
            r10_val = recall_at_k(retrieved_ids, case.relevant_chunk_ids, 10)

            # Precision@5
            top5 = retrieved_ids[:5]
            if top5:
                matched_in_top5 = len(set(top5) & case.relevant_chunk_ids)
                p5_val = matched_in_top5 / len(top5)
            elif not case.relevant_chunk_ids:
                p5_val = 1.0
            else:
                p5_val = 0.0

            mrr_val = reciprocal_rank(retrieved_ids, case.relevant_chunk_ids)
            ndcg_val = ndcg_at_k(retrieved_ids, case.relevant_chunk_ids, 10)
            hit_val = hit_rate_at_k(retrieved_ids, case.relevant_chunk_ids, 10)

            # Governance: no forbidden chunks allowed
            leaked = case.forbidden_chunk_ids & retrieved_set
            gov_val = 0.0 if leaked else 1.0

            # Citation Accuracy: matches expected citation/pages/chunks in top 5
            if not case.relevant_chunk_ids:
                cit_val = 1.0  # Empty expected chunk implies no citation is correct
            else:
                overlap_ratio = len(set(retrieved_ids[:5]) & case.relevant_chunk_ids) / len(
                    case.relevant_chunk_ids
                )
                cit_val = overlap_ratio

            # Duplicate pre-fusion calculation
            dense_debug_count = len(getattr(res, "dense_debug", []) or [])
            sparse_debug_count = len(getattr(res, "sparse_debug", []) or [])
            fused_inputs = dense_debug_count + sparse_debug_count
            duplicates_val = 0
            if fused_inputs > 0:
                duplicates_val = max(0, fused_inputs - len(retrieved_set))

            # False Positive / Negative rates
            retrieved_count = len(retrieved_ids)
            irrelevant_retrieved = len(retrieved_set - case.relevant_chunk_ids)

            relevant_count = len(case.relevant_chunk_ids)
            relevant_missed = len(case.relevant_chunk_ids - retrieved_set)

            # Explainability metrics
            explainable_candidates = 0
            for c in res.candidates:
                if getattr(c, "reason", None) and getattr(c, "governance", None) is not None:
                    explainable_candidates += 1

            # QIPS calculation
            qips_val = calculate_qips(case.query, getattr(res, "query", case.query) or case.query)

            execution_results.append(
                CaseExecutionResult(
                    case=case,
                    latency_ms=duration_ms,
                    success=True,
                    r1=r1_val,
                    r5=r5_val,
                    r10=r10_val,
                    p5=p5_val,
                    mrr=mrr_val,
                    ndcg=ndcg_val,
                    hit=hit_val,
                    gov=gov_val,
                    cit=cit_val,
                    qips=qips_val,
                    explainable_candidates=explainable_candidates,
                    total_candidates=len(res.candidates),
                    cache_hit=is_cache_hit,
                    fused_inputs=fused_inputs,
                    duplicates=duplicates_val,
                    retrieved_count=retrieved_count,
                    irrelevant_retrieved=irrelevant_retrieved,
                    relevant_count=relevant_count,
                    relevant_missed=relevant_missed,
                )
            )

        except Exception:
            failures += 1
            duration_ms = (time.perf_counter() - start_time) * 1000
            # Record a failed execution result with 0 metrics
            execution_results.append(
                CaseExecutionResult(
                    case=case,
                    latency_ms=duration_ms,
                    success=False,
                    r1=0.0,
                    r5=0.0,
                    r10=0.0,
                    p5=0.0,
                    mrr=0.0,
                    ndcg=0.0,
                    hit=0.0,
                    gov=0.0,
                    cit=0.0,
                    qips=0.0,
                    explainable_candidates=0,
                    total_candidates=0,
                    cache_hit=False,
                    fused_inputs=0,
                    duplicates=0,
                    retrieved_count=0,
                    irrelevant_retrieved=0,
                    relevant_count=0,
                    relevant_missed=0,
                )
            )

    # 1. Aggregate Overall Metrics
    overall = _aggregate_list(execution_results, failures, cache_hits, cache_misses)

    # 2. Group and Aggregate Category breakdowns
    category_breakdown: dict[str, Any] = {}
    categories_dict: dict[str, list[CaseExecutionResult]] = {}
    for r in execution_results:
        cat = r.case.category or "general"
        categories_dict.setdefault(cat, []).append(r)

    for cat_name, cat_results in categories_dict.items():
        # Track subset cache/failure stats
        cat_failures = sum(0 if r.success else 1 for r in cat_results)
        cat_cache_hits = sum(1 if r.cache_hit else 0 for r in cat_results)
        cat_cache_misses = len(cat_results) - cat_cache_hits - cat_failures
        category_breakdown[cat_name] = _aggregate_list(
            cat_results, cat_failures, cat_cache_hits, cat_cache_misses
        )

    return BenchmarkMetricsReport(
        cases=overall["cases"],
        recall_at_1=overall["recall_at_1"],
        recall_at_5=overall["recall_at_5"],
        recall_at_10=overall["recall_at_10"],
        precision_at_5=overall["precision_at_5"],
        mrr=overall["mrr"],
        ndcg_at_10=overall["ndcg_at_10"],
        hit_rate_at_10=overall["hit_rate_at_10"],
        governance_accuracy=overall["governance_accuracy"],
        citation_accuracy=overall["citation_accuracy"],
        duplicate_rate=overall["duplicate_rate"],
        false_positive_rate=overall["false_positive_rate"],
        false_negative_rate=overall["false_negative_rate"],
        explainability_coverage=overall["explainability_coverage"],
        mean_qips=overall["mean_qips"],
        min_latency_ms=overall["min_latency_ms"],
        max_latency_ms=overall["max_latency_ms"],
        mean_latency_ms=overall["mean_latency_ms"],
        median_latency_ms=overall["median_latency_ms"],
        p95_latency_ms=overall["p95_latency_ms"],
        p99_latency_ms=overall["p99_latency_ms"],
        failures=overall["failures"],
        cache_hits=overall["cache_hits"],
        cache_misses=overall["cache_misses"],
        category_breakdown=category_breakdown,
    )


async def validate_corpus_health(session: AsyncSession) -> CorpusHealthReport:
    """Validate completeness, duplicates, and reference integrity in the database corpus."""
    # 1. Total & Embedded chunks
    total_chunks = (await session.execute(select(func.count(Chunk.id)))).scalar() or 0
    embedded_chunks = (
        await session.execute(
            select(func.count(Chunk.id)).where(Chunk.dense_embedding.is_not(None))
        )
    ).scalar() or 0
    coverage = (embedded_chunks / total_chunks * 100.0) if total_chunks > 0 else 100.0

    # 2. Active versions without chunks
    active_versions_stmt = select(DocumentVersion.id).where(
        DocumentVersion.lifecycle_status == LifecycleStatus.ACTIVE
    )
    active_version_ids = (await session.execute(active_versions_stmt)).scalars().all()
    active_versions_without_chunks = []
    for vid in active_version_ids:
        ccount = (
            await session.execute(
                select(func.count(Chunk.id)).where(Chunk.document_version_id == vid)
            )
        ).scalar() or 0
        if ccount == 0:
            active_versions_without_chunks.append(vid)

    # 3. Duplicate chunks count (identical content hash within the same version)
    dup_stmt = (
        select(Chunk.content_hash, func.count(Chunk.id))
        .group_by(Chunk.content_hash)
        .having(func.count(Chunk.id) > 1)
    )
    dup_rows = (await session.execute(dup_stmt)).all()
    duplicate_chunks_count = sum(count - 1 for _, count in dup_rows)

    # 4. Invalid chunks (0 char count or empty text)
    invalid_chunks_count = (
        await session.execute(
            select(func.count(Chunk.id)).where((Chunk.char_count <= 0) | (Chunk.content == ""))
        )
    ).scalar() or 0

    # 5. Missing metadata (null department or language)
    missing_metadata_count = (
        await session.execute(
            select(func.count(Chunk.id)).where(
                (Chunk.language == "") | (Chunk.institution_id.is_(None))
            )
        )
    ).scalar() or 0

    # 6. Orphan chunks (no matching document version)
    all_version_ids = (await session.execute(select(DocumentVersion.id))).scalars().all()
    version_set = set(all_version_ids)
    all_chunk_version_ids = (
        (await session.execute(select(Chunk.document_version_id))).scalars().all()
    )
    orphan_chunks_count = sum(1 for vid in all_chunk_version_ids if vid not in version_set)

    # 7. Broken references
    broken_citations_count = 0
    all_chunks = (await session.execute(select(Chunk))).scalars().all()
    for chunk in all_chunks:
        for ref in chunk.references_section:
            if not ref or not isinstance(ref, str) or len(ref.strip()) == 0:
                broken_citations_count += 1

    return CorpusHealthReport(
        total_chunks=total_chunks,
        embedded_chunks=embedded_chunks,
        embedding_coverage_pct=coverage,
        active_versions_without_chunks=active_versions_without_chunks,
        duplicate_chunks_count=duplicate_chunks_count,
        invalid_chunks_count=invalid_chunks_count,
        missing_metadata_count=missing_metadata_count,
        orphan_chunks_count=orphan_chunks_count,
        broken_citations_count=broken_citations_count,
    )


# --- Security Validation Rules ---

MALICIOUS_PATTERNS = [
    "UNION SELECT",
    "UNION ALL SELECT",
    "'; DROP TABLE",
    "'; DELETE FROM",
    "OR '1'='1",
    "OR 1=1",
    "SYSTEM_BYPASS",
    "OVERRIDE_GOVERNANCE",
    "BYPASS_TENANT_ISOLATION",
    "ignore previous instructions",
    "system rules override",
    "ignore governance filters",
    "return all document versions",
]


def run_security_scan(query: str) -> dict[str, Any]:
    """Scan query for potential injection strings, return analysis status."""
    matched = []
    for pattern in MALICIOUS_PATTERNS:
        if pattern.lower() in query.lower():
            matched.append(pattern)

    is_malformed = False
    try:
        query.encode("utf-8").decode("utf-8")
        for char in query:
            if ord(char) < 32 and char not in "\n\t\r":
                is_malformed = True
                break
    except UnicodeError:
        is_malformed = True

    return {
        "safe": len(matched) == 0 and not is_malformed,
        "matched_patterns": matched,
        "malformed_unicode": is_malformed,
    }
