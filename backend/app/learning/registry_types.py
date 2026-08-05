"""Learning Artifact Registry — pure types and deterministic identity.

The registry is the single source of truth for every generated learning artifact
(quizzes, flashcards, practice, assessment, …). This module holds the enums and the
deterministic hashing that make artifacts reproducible, deduplicable, and safely
cacheable — with no SQLAlchemy or I/O, so it is trivially testable.
"""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from typing import Any


class ArtifactType(StrEnum):
    QUIZ = "quiz"
    FLASHCARD = "flashcard"
    PRACTICE = "practice"
    ASSESSMENT = "assessment"
    REVISION = "revision"
    STUDY_PLAN = "study_plan"


class ArtifactLifecycleState(StrEnum):
    DRAFT = "draft"
    VALIDATED = "validated"
    PUBLISHED = "published"
    ARCHIVED = "archived"
    DEPRECATED = "deprecated"
    SUPERSEDED = "superseded"
    DELETED = "deleted"


class ArtifactStatus(StrEnum):
    """Health/validity, distinct from lifecycle. Governance flips VALID→INVALID
    when a source version is no longer active."""

    PENDING = "pending"
    VALID = "valid"
    INVALID = "invalid"


# Legal lifecycle transitions. Every transition is audited; an illegal one is
# rejected before it can be persisted (the registry cannot express an illegal move).
LIFECYCLE_TRANSITIONS: dict[ArtifactLifecycleState, frozenset[ArtifactLifecycleState]] = {
    ArtifactLifecycleState.DRAFT: frozenset(
        {ArtifactLifecycleState.VALIDATED, ArtifactLifecycleState.DELETED}
    ),
    ArtifactLifecycleState.VALIDATED: frozenset(
        {
            ArtifactLifecycleState.PUBLISHED,
            ArtifactLifecycleState.ARCHIVED,
            ArtifactLifecycleState.SUPERSEDED,
            ArtifactLifecycleState.DELETED,
        }
    ),
    ArtifactLifecycleState.PUBLISHED: frozenset(
        {
            ArtifactLifecycleState.ARCHIVED,
            ArtifactLifecycleState.DEPRECATED,
            ArtifactLifecycleState.SUPERSEDED,
        }
    ),
    ArtifactLifecycleState.ARCHIVED: frozenset({ArtifactLifecycleState.DELETED}),
    ArtifactLifecycleState.DEPRECATED: frozenset(
        {ArtifactLifecycleState.ARCHIVED, ArtifactLifecycleState.DELETED}
    ),
    ArtifactLifecycleState.SUPERSEDED: frozenset({ArtifactLifecycleState.ARCHIVED}),
    ArtifactLifecycleState.DELETED: frozenset(),  # terminal
}


def can_transition(src: ArtifactLifecycleState, dst: ArtifactLifecycleState) -> bool:
    return dst in LIFECYCLE_TRANSITIONS.get(src, frozenset())


def compute_content_hash(payload: dict[str, Any]) -> str:
    """Stable hash of the artifact's content — order-independent, so the same
    content always hashes the same."""
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def compute_version(
    *,
    artifact_type: ArtifactType,
    corpus_version: str,
    prompt_version: str,
    generator_version: str,
    content_hash: str,
) -> str:
    """Deterministic artifact version. Identical context + prompt + corpus +
    generation parameters + content → identical version; any change to the evidence
    (corpus_version / content_hash) yields a new version."""
    material = "␟".join(
        [artifact_type.value, corpus_version, prompt_version, generator_version, content_hash]
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


def compute_cache_key(
    *,
    artifact_type: ArtifactType,
    logical_key: str,
    corpus_version: str,
    prompt_version: str,
    evaluation_version: str,
) -> str:
    """Deterministic cache key. Because the corpus/prompt/evaluation versions are
    part of the key, bumping any of them naturally misses the old entry — the cache
    can never serve an artifact built against stale inputs."""
    material = "␟".join(
        [
            "cache",
            artifact_type.value,
            logical_key,
            corpus_version,
            prompt_version,
            evaluation_version,
        ]
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]
