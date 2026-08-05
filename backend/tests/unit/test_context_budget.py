"""Token budget management (brief §9)."""

from __future__ import annotations

from app.context.budget import fit_budget
from app.context.types import BlockOrigin

from tests.context_fixtures import make_block


def test_fits_within_budget() -> None:
    a = make_block(content="a", token_count=30, rerank_rank=1)
    b = make_block(content="b", token_count=30, rerank_rank=2)
    kept, dropped, total, over, _ = fit_budget([a, b], budget=100)
    assert len(kept) == 2
    assert dropped == []
    assert total == 60
    assert not over


def test_drops_whole_lowest_priority_group_over_budget() -> None:
    a = make_block(content="a", token_count=60, rerank_rank=1)
    b = make_block(content="b", token_count=60, rerank_rank=2)
    kept, dropped, total, over, decisions = fit_budget([a, b], budget=100)
    assert kept == [a]
    assert dropped == [b]
    assert total == 60
    assert not over
    assert any(d.action == "dropped_over_budget" for d in decisions)


def test_top_group_kept_even_if_alone_over_budget() -> None:
    big = make_block(content="big", token_count=500, rerank_rank=1)
    kept, dropped, total, over, decisions = fit_budget([big], budget=100)
    assert kept == [big]  # never drop the most critical evidence
    assert over
    assert any(d.action == "kept_over_budget" for d in decisions)


def test_grouped_blocks_are_kept_or_dropped_together() -> None:
    rule = make_block(content="rule", token_count=60, rerank_rank=1, group_id=1)
    exc = make_block(content="exc", token_count=60, rerank_rank=2, group_id=1)
    # Group totals 120 > 100 and is the only (top) group → kept whole, over budget.
    kept, dropped, _total, over, _ = fit_budget([rule, exc], budget=100)
    assert {b.chunk_id for b in kept} == {rule.chunk_id, exc.chunk_id}
    assert over


def test_retrieved_evidence_is_prioritised_over_expanded() -> None:
    expanded = make_block(
        content="expanded", token_count=60, rerank_rank=1, origin=BlockOrigin.EXPANDED_PARENT
    )
    retrieved = make_block(content="retrieved", token_count=60, rerank_rank=2)
    kept, dropped, _t, _o, _d = fit_budget([expanded, retrieved], budget=60)
    assert kept == [retrieved]  # retrieved wins the single slot
    assert dropped == [expanded]
