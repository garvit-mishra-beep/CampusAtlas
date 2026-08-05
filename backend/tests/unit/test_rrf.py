"""Reciprocal Rank Fusion tests (brief §6, docs/05 §3.3)."""

from __future__ import annotations

import uuid

from app.retrieval.rrf import RankedItem, reciprocal_rank_fusion

A = uuid.UUID(int=1)
B = uuid.UUID(int=2)
C = uuid.UUID(int=3)


def _items(*pairs):
    return [RankedItem(chunk_id=cid, rank=rank) for cid, rank in pairs]


def test_rrf_formula_matches_the_definition() -> None:
    # A: dense rank 1 + sparse rank 1 = 1/(60+1) + 1/(60+1)
    fused = reciprocal_rank_fusion(_items((A, 1)), _items((A, 1)), k=60)
    assert len(fused) == 1
    assert fused[0].rrf_score == 2 * (1 / 61)


def test_appearing_in_both_legs_outranks_one_leg() -> None:
    # A in both legs (rank 2 each); B only dense (rank 1).
    dense = _items((B, 1), (A, 2))
    sparse = _items((A, 1))
    fused = reciprocal_rank_fusion(dense, sparse, k=60)
    order = [e.chunk_id for e in fused]
    # A: 1/62 + 1/61 ; B: 1/61 — A wins by appearing in both legs.
    assert order[0] == A
    assert order[1] == B


def test_deduplicates_across_legs() -> None:
    fused = reciprocal_rank_fusion(_items((A, 1)), _items((A, 1), (B, 2)), k=60)
    assert sorted(e.chunk_id for e in fused) == sorted([A, B])
    assert len({e.chunk_id for e in fused}) == 2


def test_carries_source_ranks() -> None:
    fused = reciprocal_rank_fusion(_items((A, 3)), _items((A, 7)), k=60)
    assert fused[0].dense_rank == 3
    assert fused[0].sparse_rank == 7


def test_missing_from_a_leg_has_none_rank() -> None:
    fused = reciprocal_rank_fusion(_items((A, 1)), _items((B, 1)), k=60)
    by_id = {e.chunk_id: e for e in fused}
    assert by_id[A].sparse_rank is None
    assert by_id[B].dense_rank is None


def test_final_rank_is_contiguous_and_ordered() -> None:
    fused = reciprocal_rank_fusion(_items((A, 1), (B, 2), (C, 3)), [], k=60)
    assert [e.final_rank for e in fused] == [1, 2, 3]
    assert [e.chunk_id for e in fused] == [A, B, C]


def test_ties_are_broken_deterministically_by_chunk_id() -> None:
    # A and B both appear only in dense at rank 1 (impossible in one list, but
    # with equal scores the tie-break must be stable) — simulate equal scores by
    # equal ranks across legs.
    fused_1 = reciprocal_rank_fusion(_items((B, 1)), _items((A, 1)), k=60)
    fused_2 = reciprocal_rank_fusion(_items((A, 1)), _items((B, 1)), k=60)
    # Same score for both; order is by chunk id ascending, regardless of inputs.
    assert [e.chunk_id for e in fused_1] == [A, B]
    assert [e.chunk_id for e in fused_2] == [A, B]


def test_empty_inputs_produce_no_entries() -> None:
    assert reciprocal_rank_fusion([], [], k=60) == []


def test_smaller_k_sharpens_rank_influence() -> None:
    # With small k, rank differences matter more.
    sharp = reciprocal_rank_fusion(_items((A, 1)), [], k=1)[0].rrf_score
    flat = reciprocal_rank_fusion(_items((A, 1)), [], k=1000)[0].rrf_score
    assert sharp > flat
