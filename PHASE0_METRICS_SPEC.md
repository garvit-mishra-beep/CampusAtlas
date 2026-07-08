# PHASE0_METRICS_SPEC.md

## Overview
This document defines the evaluation metrics used in Phase 0 of the CampusAtlas RAG evaluation framework. All metrics are implemented as pure Python functions in `evaluation/metrics.py` and are designed to be easily unit‑tested, composable, and extensible.

## Core Retrieval Metrics
These metrics operate on a ranked list of retrieved document IDs (`retrieved_ids`) and a set of ground‑truth relevant document IDs (`gold_ids`).

### Recall@K
\[
\text{Recall@K} = \frac{| \text{retrieved}_{:K} \cap \text{gold} |}{|\text{gold}|}
\]
- **Purpose**: Measures the fraction of relevant documents retrieved within the top K results.
- **Edge Cases**: If `gold` is empty, returns 0.0.
- **Implementation**: `recall_at_k(retrieved_ids: List[str], gold_ids: Set[str], k: int) -> float`

### Mean Reciprocal Rank (MRR)
\[
\text{MRR} = \frac{1}{|Q|} \sum_{q\in Q} \frac{1}{\text{rank}_q}
\]
where `rank_q` is the position of the first relevant document for query *q* (or ∞ if none).
- **Purpose**: Captures how high the first relevant result appears.
- **Implementation**: `mean_reciprocal_rank(retrieved_ids: List[str], gold_ids: Set[str]) -> float`

### Normalized Discounted Cumulative Gain@K (nDCG@K)
Binary relevance (1 if in `gold`, else 0).
\[
\text{DCG@K} = \sum_{i=1}^{K} \frac{2^{rel_i} - 1}{\log_2(i + 1)} \quad \text{(with } rel_i \in \{0,1\}\text{)} \\
\text{IDCG@K} = \sum_{i=1}^{\min(|gold|, K)} \frac{2^{1} - 1}{\log_2(i + 1)} \\
\text{nDCG@K} = \frac{\text{DCG@K}}{\text{IDCG@K}}
\]
- **Purpose**: Measures ranking quality, giving higher weight to top ranks.
- **Implementation**: `ndcg_at_k(retrieved_ids: List[str], gold_ids: Set[str], k: int) -> float`

### Mean Average Precision (MAP)
\[
\text{AP} = \frac{1}{|gold|} \sum_{k=1}^{N} P(k) \times rel_k \\
\text{MAP} = \frac{1}{|Q|} \sum_{q\in Q} \text{AP}_q
\]
where `P(k)` is precision at cut‑off *k* and `rel_k` is relevance (0/1) at rank *k*.
- **Purpose**: Evaluates precision across the entire recall spectrum.
- **Implementation**: `mean_average_precision(retrieved_ids: List[str], gold_ids: Set[str]) -> float`

## Generation‑Aware Metrics
These metrics require the generated answer and, optionally, citation information returned by the RAG service.

### Citation Accuracy
\[
\text{Citation Accuracy} = \frac{|\{c \in \text{cited\_docids} \mid c \in \text{gold\_docids}\}|}{|\text{cited\_docids}|}
\]
- **Purpose**: Measures the proportion of cited documents that are truly relevant.
- **Edge Cases**: If no citations are returned, define as 0.0 (or treat as undefined and exclude from averaging; implementation chooses 0.0).
- **Implementation**: `citation_accuracy(cited_docids: List[str], gold_ids: Set[str]) -> float`

### Grounding Accuracy (aka Faithfulness)
Uses the `GroundingVerifier` to compare each sentence in the generated answer with the retrieved chunks.
\[
\text{Grounding Accuracy} = \frac{|\{s \in \text{sentences} \mid \text{Verifier}(s, \text{chunks}) \ge \tau\}|}{|\text{sentences}|}
\]
where τ is a similarity threshold (default 0.75 cosine similarity of sentence embeddings).
- **Purpose**: Measures the fraction of answerable statements that are supported by the retrieved evidence.
- **Implementation**: `grounding_accuracy(answer: str, retrieved_chunks: List[str], verifier: GroundingVerifier) -> float`

### Hallucination Rate
\[
\text{Hallucination Rate} = 1 - \text{Grounding Accuracy}
\]
- **Purpose**: Direct complement of grounding; proportion of answer content not supported by sources.
- **Implementation**: `hallucination_rate(answer: str, retrieved_chunks: List[str], verifier: GroundingVerifier) -> float`

### Latency Metrics
Collected by the benchmark orchestrator, not part of `metrics.py`:
- **Mean Latency**: average wall‑clock time from request send to response receipt.
- **p95 Latency**: 95th percentile latency across queries.
- **Throughput**: queries per second (if load‑tested).

## Aggregation & Uncertainty
For each metric across a query set:
- **Mean**: arithmetic mean.
- **95 % Confidence Interval**: bootstrap resampling (1 000 replicates) of the per‑query scores.
- Implementation located in `benchmark.py` (`bootstrap_ci` helper).

## Extensibility Guidelines
1. **Pure Functions**: New metrics must accept only the necessary inputs (retrieved IDs, gold IDs, answer text, etc.) and return a float or dict.
2. **Type Hints**: Use `List`, `Set`, `Tuple` from `typing`; return `float`.
3. **Docstring**: Include formula, purpose, edge‑case handling, and an example.
4. **Unit Tests**: Place in `tests/test_metrics.py`; test typical, edge, and empty‑set cases.
5. **No External State**: Avoid reliance on globals or mutable defaults to guarantee reproducibility.

## Reference Implementation (metrics.py)
```python
from __future__ import annotations
from typing import List, Set
import math

def recall_at_k(retrieved_ids: List[str], gold_ids: Set[str], k: int) -> float:
    if not gold_ids:
        return 0.0
    hits = len(set(retrieved_ids[:k]) & gold_ids)
    return hits / len(gold_ids)

def mean_reciprocal_rank(retrieved_ids: List[str], gold_ids: Set[str]) -> float:
    for i, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in gold_ids:
            return 1.0 / i
    return 0.0

def ndcg_at_k(retrieved_ids: List[str], gold_ids: Set[str], k: int) -> float:
    def rel(i: int) -> float:
        return 1.0 if retrieved_ids[i] in gold_ids else 0.0
    dcg = sum(rel(i) / math.log2(i + 2) for i in range(min(k, len(retrieved_ids))))
    ideal_hits = min(len(gold_ids), k)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0

def mean_average_precision(retrieved_ids: List[str], gold_ids: Set[str]) -> float:
    if not gold_ids:
        return 0.0
    hits = 0
    sum_prec = 0.0
    for i, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in gold_ids:
            hits += 1
            sum_prec += hits / i
    return sum_prec / len(gold_ids)

def citation_accuracy(cited_docids: List[str], gold_ids: Set[str]) -> float:
    if not cited_docids:
        return 0.0
    correct = sum(1 for doc in cited_docids if doc in gold_ids)
    return correct / len(cited_docids)

# Grounding and hallucination metrics rely on the imported GroundingVerifier.
```
---