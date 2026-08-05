"""LearningArtifactRegistry — the single source of truth for learning artifacts.

Every learning engine (quiz, flashcard, practice, assessment, …) registers its
output here rather than persisting its own. The registry owns: deterministic
versioning, deduplication, lifecycle (auditable transitions), evaluation linkage,
governance inheritance from the source corpus, caching, and observability. It reuses
existing platform services (governance lifecycle enum, observability logger) and
never modifies them.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.learning.registry_cache import InMemoryArtifactCache
from app.learning.registry_metrics import record_registry_metrics
from app.learning.registry_repository import ArtifactFilter, LearningArtifactRepository
from app.learning.registry_types import (
    ArtifactLifecycleState,
    ArtifactStatus,
    ArtifactType,
    can_transition,
    compute_cache_key,
    compute_content_hash,
    compute_version,
)
from app.models.document_version import DocumentVersion
from app.models.enums import LifecycleStatus
from app.models.learning import LearningArtifact, LearningArtifactEvent


class IllegalLifecycleTransition(ValueError):
    """Raised when a lifecycle move is not allowed from the current state."""


@dataclass(frozen=True, slots=True)
class RegisterInput:
    artifact_type: ArtifactType
    logical_key: str  # identifies the "same" artifact across versions
    institution_id: uuid.UUID
    corpus_version: str
    prompt_version: str
    generator_version: str
    payload: dict[str, Any]
    evaluation_version: str = ""
    grounding_score: float = 0.0
    citation_coverage: float = 0.0
    difficulty: str | None = None
    bloom: str | None = None
    course: str | None = None
    subject: str | None = None
    unit: str | None = None
    topic: str | None = None
    concept: str | None = None
    source_chunk_ids: list[str] = field(default_factory=list)
    source_document_version_ids: list[str] = field(default_factory=list)
    citation_ids: list[str] = field(default_factory=list)
    generation_metadata: dict[str, Any] | None = None
    learning_metadata: dict[str, Any] | None = None
    observability_metadata: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class RegisterResult:
    artifact: LearningArtifact
    deduplicated: bool
    version: str


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


class LearningArtifactRegistry:
    def __init__(
        self, session: AsyncSession, *, cache: InMemoryArtifactCache | None = None
    ) -> None:
        self._session = session
        self._repo = LearningArtifactRepository(session)
        self._cache = cache

    # --- registration (versioning + dedup) ---------------------------------

    async def register(self, inp: RegisterInput) -> RegisterResult:
        start = time.perf_counter()
        content_hash = compute_content_hash(inp.payload)
        version = compute_version(
            artifact_type=inp.artifact_type,
            corpus_version=inp.corpus_version,
            prompt_version=inp.prompt_version,
            generator_version=inp.generator_version,
            content_hash=content_hash,
        )

        existing = await self._repo.find_duplicate(inp.logical_key, version)
        if existing is not None:
            record_registry_metrics(
                artifact_type=inp.artifact_type.value,
                action="dedup",
                version=version,
                deduplicated=True,
                latency_ms=_ms(start),
            )
            return RegisterResult(artifact=existing, deduplicated=True, version=version)

        artifact = LearningArtifact(
            logical_key=inp.logical_key,
            artifact_type=inp.artifact_type.value,
            version=version,
            content_hash=content_hash,
            corpus_version=inp.corpus_version,
            prompt_version=inp.prompt_version,
            generator_version=inp.generator_version,
            evaluation_version=inp.evaluation_version,
            institution_id=inp.institution_id,
            grounding_score=inp.grounding_score,
            citation_coverage=inp.citation_coverage,
            difficulty=inp.difficulty,
            bloom=inp.bloom,
            course=inp.course,
            subject=inp.subject,
            unit=inp.unit,
            topic=inp.topic,
            concept=inp.concept,
            source_chunk_ids=list(inp.source_chunk_ids),
            source_document_version_ids=list(inp.source_document_version_ids),
            citation_ids=list(inp.citation_ids),
            payload=inp.payload,
            generation_metadata=inp.generation_metadata,
            learning_metadata=inp.learning_metadata,
            observability_metadata=inp.observability_metadata,
            status=ArtifactStatus.PENDING.value,
            lifecycle_state=ArtifactLifecycleState.DRAFT.value,
        )
        await self._repo.add(artifact)
        await self._record_event(
            artifact, from_state=None, to_state=ArtifactLifecycleState.DRAFT, action="create"
        )

        if self._cache is not None:
            self._cache.set(self._cache_key(inp), version)

        record_registry_metrics(
            artifact_type=inp.artifact_type.value,
            action="register",
            version=version,
            grounding_score=inp.grounding_score,
            citation_coverage=inp.citation_coverage,
            lifecycle_state=ArtifactLifecycleState.DRAFT.value,
            status=ArtifactStatus.PENDING.value,
            latency_ms=_ms(start),
        )
        return RegisterResult(artifact=artifact, deduplicated=False, version=version)

    def _cache_key(self, inp: RegisterInput) -> str:
        return compute_cache_key(
            artifact_type=inp.artifact_type,
            logical_key=inp.logical_key,
            corpus_version=inp.corpus_version,
            prompt_version=inp.prompt_version,
            evaluation_version=inp.evaluation_version,
        )

    # --- lookup ------------------------------------------------------------

    async def get(self, artifact_id: uuid.UUID) -> LearningArtifact | None:
        return await self._repo.get_by_id(artifact_id)

    async def find(self, logical_key: str, version: str) -> LearningArtifact | None:
        return await self._repo.find_duplicate(logical_key, version)

    async def list_artifacts(
        self,
        f: ArtifactFilter,
        *,
        limit: int = 50,
        offset: int = 0,
        sort_by: str = "created_at",
        descending: bool = True,
    ) -> tuple[list[LearningArtifact], int]:
        return await self._repo.list_artifacts(
            f, limit=limit, offset=offset, sort_by=sort_by, descending=descending
        )

    async def versions(self, logical_key: str) -> list[LearningArtifact]:
        return await self._repo.list_versions(logical_key)

    async def events(self, artifact_id: uuid.UUID) -> list[LearningArtifactEvent]:
        return await self._repo.list_events(artifact_id)

    # --- lifecycle (auditable) ---------------------------------------------

    async def transition(
        self,
        artifact_id: uuid.UUID,
        to_state: ArtifactLifecycleState,
        *,
        actor_id: uuid.UUID | None = None,
        reason: str | None = None,
    ) -> LearningArtifact:
        artifact = await self._require(artifact_id)
        current = ArtifactLifecycleState(artifact.lifecycle_state)
        if not can_transition(current, to_state):
            raise IllegalLifecycleTransition(
                f"Cannot move artifact from {current.value} to {to_state.value}."
            )
        start = time.perf_counter()
        artifact.lifecycle_state = to_state.value
        await self._record_event(
            artifact,
            from_state=current,
            to_state=to_state,
            action="transition",
            actor_id=actor_id,
            reason=reason,
        )
        record_registry_metrics(
            artifact_type=artifact.artifact_type,
            action="lifecycle",
            version=artifact.version,
            lifecycle_state=to_state.value,
            status=artifact.status,
            latency_ms=_ms(start),
        )
        return artifact

    # --- evaluation + governance -------------------------------------------

    async def validate(
        self,
        artifact_id: uuid.UUID,
        *,
        evaluation_id: str,
        evaluation_result: dict[str, Any],
        quality_passed: bool,
        evaluation_version: str = "",
        actor_id: uuid.UUID | None = None,
    ) -> LearningArtifact:
        """Attach an evaluation result and (re)derive validity, including the
        governance-inheritance check. Never bypasses evaluation."""
        artifact = await self._require(artifact_id)
        start = time.perf_counter()
        governance_ok = await self._source_versions_active(artifact.source_document_version_ids)
        valid = quality_passed and governance_ok

        artifact.evaluation_id = evaluation_id
        artifact.evaluation_result = evaluation_result
        if evaluation_version:
            artifact.evaluation_version = evaluation_version
        artifact.status = (ArtifactStatus.VALID if valid else ArtifactStatus.INVALID).value

        if valid and artifact.lifecycle_state == ArtifactLifecycleState.DRAFT.value:
            await self._record_event(
                artifact,
                from_state=ArtifactLifecycleState.DRAFT,
                to_state=ArtifactLifecycleState.VALIDATED,
                action="validate",
                actor_id=actor_id,
            )
            artifact.lifecycle_state = ArtifactLifecycleState.VALIDATED.value

        record_registry_metrics(
            artifact_type=artifact.artifact_type,
            action="validate",
            version=artifact.version,
            grounding_score=artifact.grounding_score,
            citation_coverage=artifact.citation_coverage,
            lifecycle_state=artifact.lifecycle_state,
            status=artifact.status,
            evaluation_passed=valid,
            latency_ms=_ms(start),
        )
        return artifact

    async def reconcile_governance(
        self, artifact_id: uuid.UUID, *, actor_id: uuid.UUID | None = None
    ) -> LearningArtifact:
        """Re-check governance inheritance: if any source version is no longer
        active, invalidate the artifact so it can never be served from retired
        academic content."""
        artifact = await self._require(artifact_id)
        ok = await self._source_versions_active(artifact.source_document_version_ids)
        if not ok and artifact.status != ArtifactStatus.INVALID.value:
            artifact.status = ArtifactStatus.INVALID.value
            await self._record_event(
                artifact,
                from_state=ArtifactLifecycleState(artifact.lifecycle_state),
                to_state=ArtifactLifecycleState(artifact.lifecycle_state),
                action="governance_invalidate",
                actor_id=actor_id,
                reason="A source document version is no longer active.",
            )
        return artifact

    async def _source_versions_active(self, version_ids: list[Any]) -> bool:
        if not version_ids:
            return True  # no governed source references → nothing to invalidate
        for raw in version_ids:
            try:
                vid = uuid.UUID(str(raw))
            except ValueError:
                return False
            stmt = select(DocumentVersion.lifecycle_status).where(DocumentVersion.id == vid)
            status = (await self._session.execute(stmt)).scalars().first()
            if status is None or status is not LifecycleStatus.ACTIVE:
                return False
        return True

    # --- helpers -----------------------------------------------------------

    async def _require(self, artifact_id: uuid.UUID) -> LearningArtifact:
        artifact = await self._repo.get_by_id(artifact_id)
        if artifact is None:
            raise LookupError(f"Learning artifact {artifact_id} not found.")
        return artifact

    async def _record_event(
        self,
        artifact: LearningArtifact,
        *,
        from_state: ArtifactLifecycleState | None,
        to_state: ArtifactLifecycleState,
        action: str,
        actor_id: uuid.UUID | None = None,
        reason: str | None = None,
    ) -> None:
        await self._repo.add_event(
            LearningArtifactEvent(
                artifact_id=artifact.id,
                from_state=from_state.value if from_state else None,
                to_state=to_state.value,
                action=action,
                actor_id=actor_id,
                reason=reason,
            )
        )
