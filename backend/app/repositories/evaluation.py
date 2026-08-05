"""EvaluationRepository — persistence for evaluation runs (Phase 9).

Data access only. Runs are append-only (immutable once written); the repository
exposes create + read (history, by-id, latest baseline), never update/delete.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evaluation_run import EvaluationRun


class EvaluationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, run: EvaluationRun) -> EvaluationRun:
        self._session.add(run)
        await self._session.flush()
        await self._session.refresh(run)
        return run

    async def get(self, run_id: uuid.UUID) -> EvaluationRun | None:
        return await self._session.get(EvaluationRun, run_id)

    async def list_recent(self, *, limit: int = 50) -> list[EvaluationRun]:
        stmt = select(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(limit)
        return list((await self._session.execute(stmt)).scalars().all())

    async def latest_baseline(self, *, build_label: str | None = None) -> EvaluationRun | None:
        """The most recent prior run to compare against. Filters to the same
        build_label when given, so a branch compares against its own history."""
        stmt = select(EvaluationRun).order_by(EvaluationRun.created_at.desc())
        if build_label is not None:
            stmt = stmt.where(EvaluationRun.build_label == build_label)
        return (await self._session.execute(stmt.limit(1))).scalars().first()
