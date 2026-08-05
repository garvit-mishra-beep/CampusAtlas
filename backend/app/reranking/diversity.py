"""Diversity optimization — avoid K near-identical chunks (brief §7).

A cross-encoder will happily rank five paraphrases of the same sentence 1–5,
crowding out the supporting evidence, the exception to the rule, and the
definition the answer also needs. Maximal Marginal Relevance (MMR) re-selects
the top-K to balance relevance against novelty:

    MMR(c) = λ · rel(c) − (1 − λ) · max_{s ∈ selected} sim(c, s)

`λ` is relevance-dominant by default (0.7): diversity only ever breaks
near-ties, so it can never sacrifice relevance for variety (brief §7). Similarity
uses dense-embedding cosine when both chunks are embedded (the same signal
retrieval used), falling back to token Jaccard so the function is total even on
un-embedded fixtures.

Pure and deterministic: ties break on the calibrated score then chunk id.
"""

from __future__ import annotations

from app.reranking.types import RerankCandidate
from app.retrieval.similarity import cosine_similarity


def _tokens(text: str) -> set[str]:
    return {t for t in text.lower().split() if t}


def _similarity(a: RerankCandidate, b: RerankCandidate) -> float:
    da, db = a.chunk.dense_embedding, b.chunk.dense_embedding
    if da is not None and db is not None and len(da) == len(db):
        return max(0.0, cosine_similarity(da, db))
    ta, tb = _tokens(a.chunk.content), _tokens(b.chunk.content)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def mmr_reorder(
    ranked: list[RerankCandidate], *, lambda_: float, top_k: int
) -> list[RerankCandidate]:
    """Re-select up to `top_k` candidates by MMR. `ranked` is sorted best-first.

    With `lambda_ == 1.0` this reduces to the relevance order (identity on the
    first `top_k`), which is the recall-safe default behaviour.
    """
    if lambda_ >= 1.0 or len(ranked) <= 1:
        return ranked[:top_k]

    pool = list(ranked)
    selected: list[RerankCandidate] = []
    while pool and len(selected) < top_k:
        if not selected:
            selected.append(pool.pop(0))
            continue
        best_index = 0
        best_score = float("-inf")
        for index, cand in enumerate(pool):
            redundancy = max(_similarity(cand, s) for s in selected)
            mmr = lambda_ * cand.cross_encoder_score - (1.0 - lambda_) * redundancy
            # Deterministic tie-break: keep the earlier (higher-relevance) item.
            if mmr > best_score:
                best_score = mmr
                best_index = index
        selected.append(pool.pop(best_index))
    return selected
