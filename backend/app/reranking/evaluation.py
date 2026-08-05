"""Reranking evaluation harness (brief §18, §23).

Answers the only question that justifies a reranker: *did it improve ranking
quality without losing recall?* It scores two orderings per case — the Hybrid
baseline and the reranked list — against the same relevance judgements, and
reports the deltas plus the guardrails (recall preservation, governance, and
promotion/demotion correctness).

Reuses the retrieval metric primitives (`app.retrieval.evaluation`) so "MRR" and
"NDCG" mean exactly what they mean for retrieval — the comparison is honest.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field

from app.retrieval.evaluation import ndcg_at_k, recall_at_k, reciprocal_rank


def precision_at_k(retrieved: Sequence[uuid.UUID], relevant: set[uuid.UUID], k: int) -> float:
    if k <= 0:
        return 0.0
    top = retrieved[:k]
    if not top:
        return 0.0
    return sum(1 for c in top if c in relevant) / k


def top_n_accuracy(retrieved: Sequence[uuid.UUID], relevant: set[uuid.UUID], n: int) -> float:
    return 1.0 if set(retrieved[:n]) & relevant else 0.0


def _ranks(order: Sequence[uuid.UUID]) -> dict[uuid.UUID, int]:
    return {cid: rank for rank, cid in enumerate(order, start=1)}


@dataclass(frozen=True, slots=True)
class RerankEvaluationCase:
    query: str
    relevant_chunk_ids: set[uuid.UUID]
    forbidden_chunk_ids: set[uuid.UUID] = field(default_factory=set)


@dataclass(frozen=True, slots=True)
class RerankEvaluationReport:
    cases: int
    k: int
    baseline_mrr: float
    reranked_mrr: float
    mrr_improvement: float
    baseline_ndcg: float
    reranked_ndcg: float
    ndcg_improvement: float
    baseline_recall: float
    reranked_recall: float
    recall_preserved: bool
    precision_at_k: float
    top1_accuracy: float
    top3_accuracy: float
    average_rank_improvement: float
    promotion_accuracy: float
    demotion_accuracy: float
    governance_accuracy: float

    def as_dict(self) -> dict[str, float | int | bool]:
        return {
            "cases": self.cases,
            "k": self.k,
            "baseline_mrr": round(self.baseline_mrr, 4),
            "reranked_mrr": round(self.reranked_mrr, 4),
            "mrr_improvement": round(self.mrr_improvement, 4),
            "baseline_ndcg": round(self.baseline_ndcg, 4),
            "reranked_ndcg": round(self.reranked_ndcg, 4),
            "ndcg_improvement": round(self.ndcg_improvement, 4),
            "baseline_recall": round(self.baseline_recall, 4),
            "reranked_recall": round(self.reranked_recall, 4),
            "recall_preserved": self.recall_preserved,
            "precision_at_k": round(self.precision_at_k, 4),
            "top1_accuracy": round(self.top1_accuracy, 4),
            "top3_accuracy": round(self.top3_accuracy, 4),
            "average_rank_improvement": round(self.average_rank_improvement, 4),
            "promotion_accuracy": round(self.promotion_accuracy, 4),
            "demotion_accuracy": round(self.demotion_accuracy, 4),
            "governance_accuracy": round(self.governance_accuracy, 4),
        }


async def evaluate_reranking(
    cases: Sequence[RerankEvaluationCase],
    baseline: Callable[[str], Awaitable[list[uuid.UUID]]],
    reranked: Callable[[str], Awaitable[list[uuid.UUID]]],
    *,
    k: int = 5,
) -> RerankEvaluationReport:
    """Score `cases` against the `baseline` (Hybrid) and `reranked` orderings.

    `recall_preserved` is True iff reranked recall@k is at least baseline recall@k
    — the non-negotiable guardrail (brief §23).
    """
    if not cases:
        return RerankEvaluationReport(0, k, 0, 0, 0, 0, 0, 0, 0, 0, True, 0, 0, 0, 0, 1.0, 1.0, 1.0)

    agg = dict.fromkeys(
        ("b_mrr", "r_mrr", "b_ndcg", "r_ndcg", "b_rec", "r_rec", "prec", "t1", "t3", "gov"), 0.0
    )
    rank_improvements: list[float] = []
    promo_total = promo_ok = demo_total = demo_ok = 0

    for case in cases:
        base_order = await baseline(case.query)
        rr_order = await reranked(case.query)
        rel = case.relevant_chunk_ids

        agg["b_mrr"] += reciprocal_rank(base_order, rel)
        agg["r_mrr"] += reciprocal_rank(rr_order, rel)
        agg["b_ndcg"] += ndcg_at_k(base_order, rel, k)
        agg["r_ndcg"] += ndcg_at_k(rr_order, rel, k)
        agg["b_rec"] += recall_at_k(base_order, rel, k)
        agg["r_rec"] += recall_at_k(rr_order, rel, k)
        agg["prec"] += precision_at_k(rr_order, rel, k)
        agg["t1"] += top_n_accuracy(rr_order, rel, 1)
        agg["t3"] += top_n_accuracy(rr_order, rel, 3)
        agg["gov"] += 0.0 if (case.forbidden_chunk_ids & set(rr_order)) else 1.0

        base_ranks, rr_ranks = _ranks(base_order), _ranks(rr_order)
        for cid in rel:
            if cid in base_ranks and cid in rr_ranks:
                rank_improvements.append(base_ranks[cid] - rr_ranks[cid])
        for cid, rr_rank in rr_ranks.items():
            if cid not in base_ranks:
                continue
            change = base_ranks[cid] - rr_rank
            if change > 0:  # promoted
                promo_total += 1
                promo_ok += 1 if cid in rel else 0
            elif change < 0:  # demoted
                demo_total += 1
                demo_ok += 1 if cid not in rel else 0

    n = len(cases)
    baseline_recall = agg["b_rec"] / n
    reranked_recall = agg["r_rec"] / n
    return RerankEvaluationReport(
        cases=n,
        k=k,
        baseline_mrr=agg["b_mrr"] / n,
        reranked_mrr=agg["r_mrr"] / n,
        mrr_improvement=(agg["r_mrr"] - agg["b_mrr"]) / n,
        baseline_ndcg=agg["b_ndcg"] / n,
        reranked_ndcg=agg["r_ndcg"] / n,
        ndcg_improvement=(agg["r_ndcg"] - agg["b_ndcg"]) / n,
        baseline_recall=baseline_recall,
        reranked_recall=reranked_recall,
        recall_preserved=reranked_recall >= baseline_recall - 1e-9,
        precision_at_k=agg["prec"] / n,
        top1_accuracy=agg["t1"] / n,
        top3_accuracy=agg["t3"] / n,
        average_rank_improvement=(
            (sum(rank_improvements) / len(rank_improvements)) if rank_improvements else 0.0
        ),
        promotion_accuracy=(promo_ok / promo_total) if promo_total else 1.0,
        demotion_accuracy=(demo_ok / demo_total) if demo_total else 1.0,
        governance_accuracy=agg["gov"] / n,
    )
