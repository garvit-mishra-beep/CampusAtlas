"""LearningArtifactRepository — the only data access for the registry.

No service reaches the artifact tables directly. Reads are institution-scoped and
filterable; writes flush within the caller's transaction so lifecycle changes and
their audit events commit atomically.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.learning import LearningArtifact, LearningArtifactEvent


@dataclass(frozen=True, slots=True)
class ArtifactFilter:
    institution_id: uuid.UUID | None = None
    artifact_type: str | None = None
    lifecycle_state: str | None = None
    status: str | None = None
    difficulty: str | None = None
    bloom: str | None = None
    course: str | None = None
    topic: str | None = None


_SORTABLE = {
    "created_at": LearningArtifact.created_at,
    "grounding_score": LearningArtifact.grounding_score,
    "updated_at": LearningArtifact.updated_at,
}


class LearningArtifactRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, artifact: LearningArtifact) -> LearningArtifact:
        self._session.add(artifact)
        await self._session.flush()
        return artifact

    async def get_by_id(self, artifact_id: uuid.UUID) -> LearningArtifact | None:
        return await self._session.get(LearningArtifact, artifact_id)

    async def find_duplicate(self, logical_key: str, version: str) -> LearningArtifact | None:
        """The dedup lookup — identical logical key + version is the same artifact."""
        stmt = select(LearningArtifact).where(
            LearningArtifact.logical_key == logical_key, LearningArtifact.version == version
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def list_versions(self, logical_key: str) -> list[LearningArtifact]:
        stmt = (
            select(LearningArtifact)
            .where(LearningArtifact.logical_key == logical_key)
            .order_by(LearningArtifact.created_at.desc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    def _apply_filter(self, stmt: Any, f: ArtifactFilter) -> Any:
        if f.institution_id is not None:
            stmt = stmt.where(LearningArtifact.institution_id == f.institution_id)
        if f.artifact_type is not None:
            stmt = stmt.where(LearningArtifact.artifact_type == f.artifact_type)
        if f.lifecycle_state is not None:
            stmt = stmt.where(LearningArtifact.lifecycle_state == f.lifecycle_state)
        if f.status is not None:
            stmt = stmt.where(LearningArtifact.status == f.status)
        if f.difficulty is not None:
            stmt = stmt.where(LearningArtifact.difficulty == f.difficulty)
        if f.bloom is not None:
            stmt = stmt.where(LearningArtifact.bloom == f.bloom)
        if f.course is not None:
            stmt = stmt.where(LearningArtifact.course == f.course)
        if f.topic is not None:
            stmt = stmt.where(LearningArtifact.topic == f.topic)
        return stmt

    async def list_artifacts(
        self,
        f: ArtifactFilter,
        *,
        limit: int = 50,
        offset: int = 0,
        sort_by: str = "created_at",
        descending: bool = True,
    ) -> tuple[list[LearningArtifact], int]:
        total_stmt = self._apply_filter(select(func.count(LearningArtifact.id)), f)
        total = int((await self._session.execute(total_stmt)).scalar_one())

        column = _SORTABLE.get(sort_by, LearningArtifact.created_at)
        order = column.desc() if descending else column.asc()
        stmt = (
            self._apply_filter(select(LearningArtifact), f)
            .order_by(order)
            .limit(limit)
            .offset(offset)
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return rows, total

    async def add_event(self, event: LearningArtifactEvent) -> LearningArtifactEvent:
        self._session.add(event)
        await self._session.flush()
        return event

    async def list_events(self, artifact_id: uuid.UUID) -> list[LearningArtifactEvent]:
        stmt = (
            select(LearningArtifactEvent)
            .where(LearningArtifactEvent.artifact_id == artifact_id)
            .order_by(LearningArtifactEvent.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())
