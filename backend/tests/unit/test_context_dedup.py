"""Context deduplication (brief §7) — remove redundancy, keep supporting evidence."""

from __future__ import annotations

from app.context.dedup import deduplicate
from app.context.types import BlockOrigin

from tests.context_fixtures import make_block


def test_exact_duplicates_are_removed() -> None:
    a = make_block(content="identical clause", content_hash="same")
    b = make_block(content="identical clause", content_hash="same")
    kept, decisions = deduplicate([a, b])
    assert kept == [a]
    assert any(d.action == "removed_duplicate" for d in decisions)


def test_strictly_contained_block_is_removed() -> None:
    big = make_block(content="the full rule and its detail", content_hash="h1")
    small = make_block(content="the full rule", content_hash="h2")
    kept, decisions = deduplicate([big, small])
    assert kept == [big]
    assert any(d.action == "removed_overlap" for d in decisions)


def test_grouped_block_is_never_removed_by_containment() -> None:
    big = make_block(content="rule and exception together", content_hash="h1")
    small = make_block(content="rule and exception", content_hash="h2", group_id=7)
    kept, _ = deduplicate([big, small])
    assert small in kept  # grouped evidence protected


def test_retrieved_block_not_evicted_by_expanded_container() -> None:
    parent = make_block(
        content="heading then the retrieved rule text",
        content_hash="h1",
        origin=BlockOrigin.EXPANDED_PARENT,
    )
    retrieved = make_block(content="the retrieved rule text", content_hash="h2")
    kept, _ = deduplicate([parent, retrieved])
    assert retrieved in kept  # supporting evidence preserved
