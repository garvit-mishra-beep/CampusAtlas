"""MMR diversity is relevance-dominant and deterministic (brief §7)."""

from __future__ import annotations

from app.reranking.diversity import mmr_reorder

from tests.reranking_fixtures import make_rerank_candidate


def test_lambda_one_is_identity_truncation() -> None:
    cands = [make_rerank_candidate(content=f"c{i}", score=1.0 - i * 0.1) for i in range(5)]
    assert mmr_reorder(cands, lambda_=1.0, top_k=3) == cands[:3]


def test_mmr_demotes_a_near_duplicate_in_favor_of_novelty() -> None:
    # Two near-identical top candidates + one distinct. With diversity on, the
    # distinct one should be selected ahead of the redundant duplicate.
    dup_a = make_rerank_candidate(content="attendance rule seventy five percent", score=0.95)
    dup_b = make_rerank_candidate(content="attendance rule seventy five percent", score=0.90)
    distinct = make_rerank_candidate(content="medical leave exemption clause", score=0.80)
    selected = mmr_reorder([dup_a, dup_b, distinct], lambda_=0.5, top_k=2)
    assert selected[0] is dup_a
    assert selected[1] is distinct  # novelty beats the redundant near-duplicate


def test_dense_embedding_similarity_is_used_when_available() -> None:
    a = make_rerank_candidate(content="x", dense=[1.0, 0.0], score=0.9)
    b = make_rerank_candidate(content="y", dense=[1.0, 0.0], score=0.8)  # identical vector
    c = make_rerank_candidate(content="z", dense=[0.0, 1.0], score=0.7)  # orthogonal
    selected = mmr_reorder([a, b, c], lambda_=0.5, top_k=2)
    assert selected[0] is a
    assert selected[1] is c  # orthogonal (novel) beats the collinear duplicate


def test_is_deterministic() -> None:
    cands = [make_rerank_candidate(content=f"c{i}", score=0.5) for i in range(4)]
    first = mmr_reorder(cands, lambda_=0.6, top_k=3)
    second = mmr_reorder(cands, lambda_=0.6, top_k=3)
    assert first == second
