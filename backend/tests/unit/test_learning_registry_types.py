"""Registry identity + cache — deterministic versioning, dedup keys, transitions."""

from __future__ import annotations

from app.learning.registry_cache import InMemoryArtifactCache
from app.learning.registry_types import (
    ArtifactLifecycleState,
    ArtifactType,
    can_transition,
    compute_cache_key,
    compute_content_hash,
    compute_version,
)


def test_content_hash_is_order_independent() -> None:
    assert compute_content_hash({"a": 1, "b": 2}) == compute_content_hash({"b": 2, "a": 1})
    assert compute_content_hash({"a": 1}) != compute_content_hash({"a": 2})


def test_version_is_deterministic_and_evidence_sensitive() -> None:
    base = {
        "artifact_type": ArtifactType.QUIZ,
        "corpus_version": "c1",
        "prompt_version": "quiz-v1",
        "generator_version": "g1",
        "content_hash": "h1",
    }
    assert compute_version(**base) == compute_version(**base)  # identical → same version
    # different evidence (content hash) → new version
    assert compute_version(**{**base, "content_hash": "h2"}) != compute_version(**base)
    # different corpus → new version
    assert compute_version(**{**base, "corpus_version": "c2"}) != compute_version(**base)


def test_cache_key_changes_with_versioned_inputs() -> None:
    base = {
        "artifact_type": ArtifactType.QUIZ,
        "logical_key": "quiz:inst:attendance:medium",
        "corpus_version": "c1",
        "prompt_version": "p1",
        "evaluation_version": "e1",
    }
    assert compute_cache_key(**base) == compute_cache_key(**base)
    assert compute_cache_key(**{**base, "corpus_version": "c2"}) != compute_cache_key(**base)
    assert compute_cache_key(**{**base, "prompt_version": "p2"}) != compute_cache_key(**base)
    assert compute_cache_key(**{**base, "evaluation_version": "e2"}) != compute_cache_key(**base)


def test_lifecycle_transitions_enforce_legal_moves() -> None:
    assert can_transition(ArtifactLifecycleState.DRAFT, ArtifactLifecycleState.VALIDATED)
    assert not can_transition(ArtifactLifecycleState.DRAFT, ArtifactLifecycleState.PUBLISHED)
    assert can_transition(ArtifactLifecycleState.PUBLISHED, ArtifactLifecycleState.ARCHIVED)
    assert not can_transition(ArtifactLifecycleState.DELETED, ArtifactLifecycleState.DRAFT)


def test_cache_hit_miss_ttl_and_invalidation() -> None:
    cache = InMemoryArtifactCache(default_ttl_seconds=3600)
    assert cache.get("k") is None  # miss
    cache.set("k", "v1")
    assert cache.get("k") == "v1"  # hit
    assert cache.hit_ratio > 0

    cache.set("expired", "v", ttl_seconds=0)  # already expired
    assert cache.get("expired") is None

    cache.set("corpus:c1:a", "x")
    cache.set("corpus:c1:b", "y")
    assert cache.invalidate_prefix("corpus:c1:") == 2
    assert cache.get("corpus:c1:a") is None
