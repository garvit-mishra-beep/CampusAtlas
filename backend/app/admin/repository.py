"""AdminRepository — data access for the admin platform (rule #4).

Every admin store goes through here; no admin service touches the DB directly.
All queries are isolated by institution_id for multi-tenancy.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.admin import (
    AdminActionLog,
    BackgroundJob,
    DictionaryVersion,
    FeatureFlag,
    Feedback,
    ModelConfiguration,
    PromptExperiment,
    PromptVersion,
    ScheduledTask,
)
from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.enums import LifecycleStatus


class AdminRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # --- admin audit --------------------------------------------------------

    async def record_action(self, **fields: Any) -> AdminActionLog:
        row = AdminActionLog(**fields)
        self._session.add(row)
        await self._session.flush()
        return row

    async def list_actions(
        self, institution_id: uuid.UUID, *, limit: int = 100, resource: str | None = None
    ) -> list[AdminActionLog]:
        stmt = (
            select(AdminActionLog)
            .where(AdminActionLog.institution_id == institution_id)
            .order_by(AdminActionLog.created_at.desc())
            .limit(limit)
        )
        if resource is not None:
            stmt = stmt.where(AdminActionLog.resource == resource)
        return list((await self._session.execute(stmt)).scalars().all())

    # --- feedback -----------------------------------------------------------

    async def add_feedback(self, **fields: Any) -> Feedback:
        row = Feedback(**fields)
        self._session.add(row)
        await self._session.flush()
        return row

    async def list_feedback(
        self,
        institution_id: uuid.UUID | None,
        *,
        limit: int = 100,
        feedback_type: str | None = None,
    ) -> list[Feedback]:
        stmt = select(Feedback).order_by(Feedback.created_at.desc()).limit(limit)
        if institution_id is not None:
            stmt = stmt.where(Feedback.institution_id == institution_id)
        if feedback_type is not None:
            stmt = stmt.where(Feedback.feedback_type == feedback_type)
        return list((await self._session.execute(stmt)).scalars().all())

    async def feedback_counts(self, institution_id: uuid.UUID | None) -> dict[str, int]:
        stmt = select(Feedback.feedback_type, func.count()).group_by(Feedback.feedback_type)
        if institution_id is not None:
            stmt = stmt.where(Feedback.institution_id == institution_id)
        return {row[0]: int(row[1]) for row in (await self._session.execute(stmt)).all()}

    # --- prompt versions ----------------------------------------------------

    async def list_prompts(
        self, institution_id: uuid.UUID, *, name: str | None = None
    ) -> list[PromptVersion]:
        stmt = (
            select(PromptVersion)
            .where(PromptVersion.institution_id == institution_id)
            .order_by(PromptVersion.created_at.desc())
        )
        if name is not None:
            stmt = stmt.where(PromptVersion.name == name)
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_prompt(
        self, institution_id: uuid.UUID, prompt_id: uuid.UUID
    ) -> PromptVersion | None:
        stmt = select(PromptVersion).where(
            PromptVersion.institution_id == institution_id, PromptVersion.id == prompt_id
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def add_prompt(self, **fields: Any) -> PromptVersion:
        row = PromptVersion(**fields)
        self._session.add(row)
        await self._session.flush()
        return row

    async def deactivate_prompts(self, institution_id: uuid.UUID, name: str) -> None:
        await self._session.execute(
            update(PromptVersion)
            .where(PromptVersion.institution_id == institution_id, PromptVersion.name == name)
            .values(active=False)
        )

    # --- dictionary versions ------------------------------------------------

    async def list_dictionaries(
        self, institution_id: uuid.UUID, *, kind: str | None = None
    ) -> list[DictionaryVersion]:
        stmt = (
            select(DictionaryVersion)
            .where(DictionaryVersion.institution_id == institution_id)
            .order_by(DictionaryVersion.created_at.desc())
        )
        if kind is not None:
            stmt = stmt.where(DictionaryVersion.kind == kind)
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_dictionary(
        self, institution_id: uuid.UUID, dictionary_id: uuid.UUID
    ) -> DictionaryVersion | None:
        stmt = select(DictionaryVersion).where(
            DictionaryVersion.institution_id == institution_id,
            DictionaryVersion.id == dictionary_id,
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def active_dictionary(
        self, institution_id: uuid.UUID, kind: str
    ) -> DictionaryVersion | None:
        stmt = (
            select(DictionaryVersion)
            .where(
                DictionaryVersion.institution_id == institution_id,
                DictionaryVersion.kind == kind,
                DictionaryVersion.active.is_(True),
            )
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def add_dictionary(self, **fields: Any) -> DictionaryVersion:
        row = DictionaryVersion(**fields)
        self._session.add(row)
        await self._session.flush()
        return row

    async def deactivate_dictionaries(self, institution_id: uuid.UUID, kind: str) -> None:
        await self._session.execute(
            update(DictionaryVersion)
            .where(
                DictionaryVersion.institution_id == institution_id, DictionaryVersion.kind == kind
            )
            .values(active=False)
        )

    # --- scheduled tasks ----------------------------------------------------

    async def list_tasks(self, institution_id: uuid.UUID) -> list[ScheduledTask]:
        stmt = (
            select(ScheduledTask)
            .where(ScheduledTask.institution_id == institution_id)
            .order_by(ScheduledTask.name)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_task(self, institution_id: uuid.UUID, task_id: uuid.UUID) -> ScheduledTask | None:
        stmt = select(ScheduledTask).where(
            ScheduledTask.institution_id == institution_id, ScheduledTask.id == task_id
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def add_task(self, **fields: Any) -> ScheduledTask:
        row = ScheduledTask(**fields)
        self._session.add(row)
        await self._session.flush()
        return row

    async def delete_task(self, task: ScheduledTask) -> None:
        await self._session.delete(task)
        await self._session.flush()

    # --- background jobs ----------------------------------------------------

    async def add_job(self, **fields: Any) -> BackgroundJob:
        row = BackgroundJob(**fields)
        self._session.add(row)
        await self._session.flush()
        return row

    async def get_job(self, institution_id: uuid.UUID, job_id: uuid.UUID) -> BackgroundJob | None:
        stmt = select(BackgroundJob).where(
            BackgroundJob.institution_id == institution_id, BackgroundJob.id == job_id
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def list_jobs(
        self, institution_id: uuid.UUID, *, limit: int = 100
    ) -> list[BackgroundJob]:
        stmt = (
            select(BackgroundJob)
            .where(BackgroundJob.institution_id == institution_id)
            .order_by(BackgroundJob.created_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def update_job(self, job: BackgroundJob, **fields: Any) -> BackgroundJob:
        for k, v in fields.items():
            setattr(job, k, v)
        self._session.add(job)
        await self._session.flush()
        return job

    # --- feature flags ------------------------------------------------------

    async def get_feature_flag(self, institution_id: uuid.UUID, name: str) -> FeatureFlag | None:
        stmt = select(FeatureFlag).where(
            FeatureFlag.institution_id == institution_id, FeatureFlag.name == name
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def list_feature_flags(self, institution_id: uuid.UUID) -> list[FeatureFlag]:
        stmt = select(FeatureFlag).where(FeatureFlag.institution_id == institution_id)
        return list((await self._session.execute(stmt)).scalars().all())

    async def set_feature_flag(
        self, institution_id: uuid.UUID, name: str, enabled: bool
    ) -> FeatureFlag:
        row = await self.get_feature_flag(institution_id, name)
        if row is None:
            row = FeatureFlag(institution_id=institution_id, name=name, enabled=enabled)
            self._session.add(row)
        else:
            row.enabled = enabled
        await self._session.flush()
        return row

    # --- prompt experiments -------------------------------------------------

    async def add_experiment(self, **fields: Any) -> PromptExperiment:
        row = PromptExperiment(**fields)
        self._session.add(row)
        await self._session.flush()
        return row

    async def get_experiment(
        self, institution_id: uuid.UUID, experiment_id: uuid.UUID
    ) -> PromptExperiment | None:
        stmt = select(PromptExperiment).where(
            PromptExperiment.institution_id == institution_id, PromptExperiment.id == experiment_id
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def list_experiments(
        self, institution_id: uuid.UUID, *, limit: int = 100
    ) -> list[PromptExperiment]:
        stmt = (
            select(PromptExperiment)
            .where(PromptExperiment.institution_id == institution_id)
            .order_by(PromptExperiment.created_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    # --- model configurations -----------------------------------------------

    async def add_model_config(self, **fields: Any) -> ModelConfiguration:
        row = ModelConfiguration(**fields)
        self._session.add(row)
        await self._session.flush()
        return row

    async def get_active_model_config(self, institution_id: uuid.UUID) -> ModelConfiguration | None:
        stmt = (
            select(ModelConfiguration)
            .where(
                ModelConfiguration.institution_id == institution_id,
                ModelConfiguration.active.is_(True),
            )
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def list_model_configs(self, institution_id: uuid.UUID) -> list[ModelConfiguration]:
        stmt = (
            select(ModelConfiguration)
            .where(ModelConfiguration.institution_id == institution_id)
            .order_by(ModelConfiguration.version.desc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def deactivate_model_configs(self, institution_id: uuid.UUID) -> None:
        await self._session.execute(
            update(ModelConfiguration)
            .where(ModelConfiguration.institution_id == institution_id)
            .values(active=False)
        )

    # --- corpus analytics ---------------------------------------------------

    async def corpus_counts(self, institution_id: uuid.UUID) -> dict[str, Any]:
        async def _scalar(stmt: Any) -> int:
            return int((await self._session.execute(stmt)).scalar_one())

        documents = await _scalar(
            select(func.count())
            .select_from(Document)
            .where(Document.institution_id == institution_id)
        )
        chunks = await _scalar(
            select(func.count()).select_from(Chunk).where(Chunk.institution_id == institution_id)
        )
        embedded = await _scalar(
            select(func.count())
            .select_from(Chunk)
            .where(Chunk.institution_id == institution_id, Chunk.embedded_at.is_not(None))
        )
        by_status = {
            row[0].value if hasattr(row[0], "value") else str(row[0]): int(row[1])
            for row in (
                await self._session.execute(
                    select(DocumentVersion.lifecycle_status, func.count())
                    .join(Document)
                    .where(Document.institution_id == institution_id)
                    .group_by(DocumentVersion.lifecycle_status)
                )
            ).all()
        }
        languages = {
            str(row[0]): int(row[1])
            for row in (
                await self._session.execute(
                    select(Chunk.language, func.count())
                    .where(Chunk.institution_id == institution_id)
                    .group_by(Chunk.language)
                )
            ).all()
        }
        return {
            "documents": documents,
            "chunks": chunks,
            "embedded_chunks": embedded,
            "embedding_coverage": round(embedded / chunks, 4) if chunks else 1.0,
            "versions_by_status": by_status,
            "superseded_versions": by_status.get(LifecycleStatus.SUPERSEDED.value, 0),
            "retired_versions": by_status.get(LifecycleStatus.RETIRED.value, 0),
            "language_distribution": languages,
        }
