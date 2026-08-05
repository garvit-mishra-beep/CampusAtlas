"""Score aggregation — per-case results → one `EvaluationReport` (brief §1).

Composes the per-stage metric primitives already shipped
(`app.retrieval.evaluation`) and aggregates the intrinsic per-case signals the
runner records (governance, grounding, citations). Deterministic and pure: the
same results always aggregate to the same report (rule #1).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from app.evaluation.golden import GoldenDataset
from app.evaluation.types import CaseResult, EvaluationReport, EvaluationScope
from app.reranking.evaluation import precision_at_k
from app.retrieval.evaluation import ndcg_at_k, recall_at_k, reciprocal_rank


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(round((pct / 100) * (len(ordered) - 1))))
    return round(ordered[idx], 2)


def _mean(values: list[float]) -> float:
    return (sum(values) / len(values)) if values else 0.0


def _avg_dicts(dicts: list[dict[str, float]]) -> dict[str, float]:
    if not dicts:
        return {}
    keys = dicts[0].keys()
    return {k: round(_mean([d.get(k, 0.0) for d in dicts]), 4) for k in keys}


def aggregate(
    results: list[CaseResult],
    *,
    dataset: GoldenDataset,
    scope: EvaluationScope,
    run_id: str,
    build_label: str,
) -> EvaluationReport:
    retrieval = _retrieval_metrics(results)
    reranking = _reranking_metrics(results) if scope != EvaluationScope.RETRIEVAL else {}
    context = _avg_dicts([r.context_metrics for r in results if r.context_metrics])
    generation = _generation_metrics(results)

    governed = [1.0 if r.governance_ok else 0.0 for r in results]
    explainable = [1.0 if r.explainable else 0.0 for r in results]
    pipeline_latencies = [float(r.latencies.get("pipeline", 0)) for r in results]

    failures = [
        {"case_id": r.case_id, "reason": r.error or "governance_leak"}
        for r in results
        if r.error or not r.governance_ok
    ]

    return EvaluationReport(
        run_id=run_id,
        created_at=datetime.now(UTC),
        dataset_name=dataset.name,
        dataset_version=dataset.version,
        dataset_checksum=dataset.checksum,
        scope=scope,
        build_label=build_label,
        case_count=len(results),
        retrieval=retrieval,
        reranking=reranking,
        context=context,
        generation=generation,
        governance_accuracy=round(_mean(governed), 4),
        hallucination_rate=generation.get("hallucination_rate", 0.0),
        citation_accuracy=generation.get("citation_accuracy", 1.0),
        explainability_coverage=round(_mean(explainable), 4),
        latency={
            "p50_ms": _percentile(pipeline_latencies, 50),
            "p95_ms": _percentile(pipeline_latencies, 95),
            "mean_ms": round(_mean(pipeline_latencies), 2),
        },
        failures=failures,
    )


def _scored(results: list[CaseResult]) -> list[CaseResult]:
    """Cases with ground-truth chunk bindings (retrieval/rerank metrics need them)."""
    return [r for r in results if r.should_answer and r.relevant_chunk_ids]


def _retrieval_metrics(results: list[CaseResult]) -> dict[str, float]:
    scored = _scored(results)
    if not scored:
        return {}

    # The retrieval/reranking metric primitives are identity-generic; their
    # signatures name uuid.UUID, but here ids are their string forms.
    def agg(fn: Callable[[CaseResult], float]) -> float:
        return round(_mean([fn(r) for r in scored]), 4)

    def rel(r: CaseResult) -> set[str]:
        return set(r.relevant_chunk_ids)

    return {
        "recall_at_1": agg(lambda r: recall_at_k(r.ranked_chunk_ids, rel(r), 1)),  # type: ignore[arg-type]
        "recall_at_5": agg(lambda r: recall_at_k(r.ranked_chunk_ids, rel(r), 5)),  # type: ignore[arg-type]
        "recall_at_10": agg(lambda r: recall_at_k(r.ranked_chunk_ids, rel(r), 10)),  # type: ignore[arg-type]
        "precision_at_5": agg(lambda r: precision_at_k(r.ranked_chunk_ids, rel(r), 5)),  # type: ignore[arg-type]
        "mrr": agg(lambda r: reciprocal_rank(r.ranked_chunk_ids, rel(r))),  # type: ignore[arg-type]
        "ndcg_at_10": agg(lambda r: ndcg_at_k(r.ranked_chunk_ids, rel(r), 10)),  # type: ignore[arg-type]
    }


def _reranking_metrics(results: list[CaseResult]) -> dict[str, float]:
    scored = _scored(results)
    if not scored:
        return {}
    base_mrr = _mean(
        [reciprocal_rank(r.baseline_chunk_ids, set(r.relevant_chunk_ids)) for r in scored]  # type: ignore[arg-type]
    )
    rr_mrr = _mean(
        [reciprocal_rank(r.ranked_chunk_ids, set(r.relevant_chunk_ids)) for r in scored]  # type: ignore[arg-type]
    )
    top1 = _mean(
        [
            1.0 if r.ranked_chunk_ids[:1] and r.ranked_chunk_ids[0] in r.relevant_chunk_ids else 0.0
            for r in scored
        ]
    )
    rank_improvement = _mean([_rank_gain(r) for r in scored])
    return {
        "baseline_mrr": round(base_mrr, 4),
        "reranked_mrr": round(rr_mrr, 4),
        "mrr_improvement": round(rr_mrr - base_mrr, 4),
        "top1_accuracy": round(top1, 4),
        "avg_rank_improvement": round(rank_improvement, 4),
    }


def _rank_gain(r: CaseResult) -> float:
    base = {cid: i for i, cid in enumerate(r.baseline_chunk_ids, 1)}
    rr = {cid: i for i, cid in enumerate(r.ranked_chunk_ids, 1)}
    gains = [base[c] - rr[c] for c in r.relevant_chunk_ids if c in base and c in rr]
    return _mean([float(g) for g in gains])


def _generation_metrics(results: list[CaseResult]) -> dict[str, float]:
    generated = [r for r in results if r.generation_metrics is not None]
    if not generated:
        return {}
    answered = [r for r in generated if r.should_answer]
    unknowns = [r for r in generated if not r.should_answer]

    hallucinated = sum(
        1 for r in answered if (r.generation_metrics or {}).get("hallucinated", 0.0) > 0
    )
    citation_ok = sum(
        1 for r in answered if (r.generation_metrics or {}).get("citation_ok", 0.0) > 0
    )
    grounded = [(r.generation_metrics or {}).get("grounding_score", 0.0) for r in generated]
    unknown_ok = sum(1 for r in unknowns if r.refused)

    n_ans = len(answered)
    return {
        "groundedness": round(_mean(grounded), 4),
        "hallucination_rate": round((hallucinated / n_ans) if n_ans else 0.0, 4),
        "faithfulness": round(1.0 - ((hallucinated / n_ans) if n_ans else 0.0), 4),
        "citation_accuracy": round((citation_ok / n_ans) if n_ans else 1.0, 4),
        "unknown_handling": round((unknown_ok / len(unknowns)) if unknowns else 1.0, 4),
    }
