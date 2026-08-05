"""Duplicate suppression collapses redundancy, preserves alternatives (brief §6)."""

from __future__ import annotations

import uuid

from app.reranking.dedup import suppress_duplicates

from tests.reranking_fixtures import make_rerank_candidate


def test_identical_content_hash_is_collapsed() -> None:
    a = make_rerank_candidate(content_hash="same", score=0.9)
    b = make_rerank_candidate(content_hash="same", score=0.4)
    kept, removed = suppress_duplicates([a, b])
    assert kept == [a]  # highest-scored representative (first) is kept
    assert removed == [str(b.chunk.id)]
    assert a.suppressed_duplicates == [str(b.chunk.id)]


def test_overlapping_same_version_is_collapsed() -> None:
    version = uuid.uuid4()
    a = make_rerank_candidate(content_hash="h1", version_id=version, start=0, end=5, score=0.9)
    b = make_rerank_candidate(content_hash="h2", version_id=version, start=3, end=8, score=0.5)
    kept, removed = suppress_duplicates([a, b])
    assert kept == [a]
    assert removed == [str(b.chunk.id)]


def test_non_overlapping_same_version_is_kept() -> None:
    version = uuid.uuid4()
    a = make_rerank_candidate(content_hash="h1", version_id=version, start=0, end=2)
    b = make_rerank_candidate(content_hash="h2", version_id=version, start=5, end=8)
    kept, removed = suppress_duplicates([a, b])
    assert len(kept) == 2
    assert removed == []


def test_different_versions_are_never_collapsed() -> None:
    # Same-priority alternatives from different documents must survive (docs/05 §3.6).
    a = make_rerank_candidate(content_hash="h1", start=0, end=5)
    b = make_rerank_candidate(content_hash="h2", start=0, end=5)  # different version id
    kept, removed = suppress_duplicates([a, b])
    assert len(kept) == 2
    assert removed == []
