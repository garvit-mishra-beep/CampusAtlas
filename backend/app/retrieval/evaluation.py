"""Retrieval evaluation harness (brief §17, docs/05 §4).

Pure metric functions plus an async runner. It answers the only question that
matters for a retrieval change: *did retrieval quality hold or improve?* — by
scoring a fixed set of {query → expected chunk ids} cases against the live
engine. Governance accuracy is measured too: a case may assert that certain
chunk ids must NEVER appear (e.g. superseded ones), and any leak fails it.

Metric conventions: relevance is binary (a chunk is relevant or not), ids are
compared by identity, and ranks are 1-indexed.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field


def recall_at_k(retrieved: Sequence[uuid.UUID], relevant: set[uuid.UUID], k: int) -> float:
    if not relevant:
        return 1.0
    top = set(retrieved[:k])
    return len(top & relevant) / len(relevant)


def hit_rate_at_k(retrieved: Sequence[uuid.UUID], relevant: set[uuid.UUID], k: int) -> float:
    return 1.0 if set(retrieved[:k]) & relevant else 0.0


def reciprocal_rank(retrieved: Sequence[uuid.UUID], relevant: set[uuid.UUID]) -> float:
    for index, chunk_id in enumerate(retrieved, start=1):
        if chunk_id in relevant:
            return 1.0 / index
    return 0.0


def ndcg_at_k(retrieved: Sequence[uuid.UUID], relevant: set[uuid.UUID], k: int) -> float:
    dcg = sum(
        1.0 / math.log2(index + 1)
        for index, chunk_id in enumerate(retrieved[:k], start=1)
        if chunk_id in relevant
    )
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(index + 1) for index in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0


@dataclass(frozen=True, slots=True)
class EvaluationCase:
    query: str
    relevant_chunk_ids: set[uuid.UUID]
    # Chunk ids that must NEVER be retrieved (governance assertions).
    forbidden_chunk_ids: set[uuid.UUID] = field(default_factory=set)


@dataclass(frozen=True, slots=True)
class EvaluationReport:
    cases: int
    recall_at_1: float
    recall_at_5: float
    recall_at_10: float
    mrr: float
    ndcg_at_10: float
    hit_rate_at_10: float
    governance_accuracy: float  # fraction of cases with zero forbidden leaks

    def as_dict(self) -> dict[str, float | int]:
        return {
            "cases": self.cases,
            "recall_at_1": round(self.recall_at_1, 4),
            "recall_at_5": round(self.recall_at_5, 4),
            "recall_at_10": round(self.recall_at_10, 4),
            "mrr": round(self.mrr, 4),
            "ndcg_at_10": round(self.ndcg_at_10, 4),
            "hit_rate_at_10": round(self.hit_rate_at_10, 4),
            "governance_accuracy": round(self.governance_accuracy, 4),
        }


async def evaluate(
    cases: Sequence[EvaluationCase],
    retrieve: Callable[[str], Awaitable[list[uuid.UUID]]],
) -> EvaluationReport:
    """Score `cases` against `retrieve` (query → ranked chunk ids)."""

    if not cases:
        return EvaluationReport(0, 0, 0, 0, 0, 0, 0, 1.0)

    totals = {"r1": 0.0, "r5": 0.0, "r10": 0.0, "mrr": 0.0, "ndcg": 0.0, "hit": 0.0, "gov": 0.0}
    for case in cases:
        retrieved = await retrieve(case.query)
        totals["r1"] += recall_at_k(retrieved, case.relevant_chunk_ids, 1)
        totals["r5"] += recall_at_k(retrieved, case.relevant_chunk_ids, 5)
        totals["r10"] += recall_at_k(retrieved, case.relevant_chunk_ids, 10)
        totals["mrr"] += reciprocal_rank(retrieved, case.relevant_chunk_ids)
        totals["ndcg"] += ndcg_at_k(retrieved, case.relevant_chunk_ids, 10)
        totals["hit"] += hit_rate_at_k(retrieved, case.relevant_chunk_ids, 10)
        leaked = case.forbidden_chunk_ids & set(retrieved)
        totals["gov"] += 0.0 if leaked else 1.0

    n = len(cases)
    return EvaluationReport(
        cases=n,
        recall_at_1=totals["r1"] / n,
        recall_at_5=totals["r5"] / n,
        recall_at_10=totals["r10"] / n,
        mrr=totals["mrr"] / n,
        ndcg_at_10=totals["ndcg"] / n,
        hit_rate_at_10=totals["hit"] / n,
        governance_accuracy=totals["gov"] / n,
    )
