"""Similarity math for the non-Postgres retrieval fallback.

Production retrieval runs on Postgres and orders by pgvector's `<=>` (cosine)
and `<#>` (negative inner product) using HNSW indexes — none of this executes
there. It exists so the full pipeline (fusion, governance, validation,
explainability) is testable end-to-end against the in-memory SQLite database,
where those operators do not exist. Prod never calls it.

Kept faithful to the operators it stands in for: `cosine_similarity` mirrors
`1 - (a <=> b)`, and `sparse_dot` mirrors `-(a <#> b)`.
"""

from __future__ import annotations

import math


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity in [-1, 1]. Zero vectors score 0 (they are rejected at
    index time by validation, so this is only a safety net)."""
    if len(a) != len(b):
        raise ValueError("dense vectors have mismatched dimensions")
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def sparse_dot(a: dict[int, float], b: dict[int, float]) -> float:
    """Inner product of two sparse term→weight maps — the sparse leg's score
    (docs/05 §3.1: inner-product similarity over `sparsevec`)."""
    # Iterate the smaller map for efficiency.
    if len(a) > len(b):
        a, b = b, a
    return sum(weight * b.get(term, 0.0) for term, weight in a.items())
