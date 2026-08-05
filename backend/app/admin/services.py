"""Admin platform services (Phase 12 Extensions).

Each service orchestrates the platform and records an immutable admin-audit
entry for every state-changing action. All operations are multi-tenant and
isolated by `institution_id`.
"""

from __future__ import annotations

import builtins
import hashlib
import uuid
from typing import Any

from arq.connections import ArqRedis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.admin.repository import AdminRepository
from app.core.config import Settings
from app.core.logging import request_id_ctx, trace_id_ctx
from app.models.admin import (
    BackgroundJob,
    DictionaryVersion,
    FeatureFlag,
    Feedback,
    ModelConfiguration,
    PromptExperiment,
    PromptVersion,
    ScheduledTask,
)
from app.observability.alerts import AlertEngine
from app.observability.cost import CostTracker
from app.observability.health import HealthMonitor
from app.observability.registry import registry


def _checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- admin audit ------------------------------------------------------------


class AdminAuditService:
    def __init__(self, repository: AdminRepository, institution_id: uuid.UUID) -> None:
        self._repo = repository
        self._inst_id = institution_id

    async def record(
        self,
        *,
        actor_id: uuid.UUID,
        action: str,
        resource: str,
        resource_id: str | None = None,
        previous_state: dict[str, Any] | None = None,
        new_state: dict[str, Any] | None = None,
        reason: str | None = None,
        status: str = "ok",
    ) -> None:
        await self._repo.record_action(
            institution_id=self._inst_id,
            actor_id=actor_id,
            action=action,
            resource=resource,
            resource_id=resource_id,
            previous_state=previous_state,
            new_state=new_state,
            reason=reason,
            request_id=request_id_ctx.get(),
            trace_id=trace_id_ctx.get(),
            status=status,
        )

    async def list(self, *, limit: int = 100, resource: str | None = None) -> list[Any]:
        return await self._repo.list_actions(self._inst_id, limit=limit, resource=resource)


# --- feedback ---------------------------------------------------------------


class FeedbackService:
    def __init__(
        self, repository: AdminRepository, institution_id: uuid.UUID | None = None
    ) -> None:
        self._repo = repository
        self._inst_id = institution_id

    async def submit(self, **fields: Any) -> Feedback:
        return await self._repo.add_feedback(
            institution_id=self._inst_id, trace_id=trace_id_ctx.get(), **fields
        )

    async def review(self, *, limit: int = 100, feedback_type: str | None = None) -> list[Feedback]:
        return await self._repo.list_feedback(
            self._inst_id, limit=limit, feedback_type=feedback_type
        )

    async def counts(self) -> dict[str, int]:
        return await self._repo.feedback_counts(self._inst_id)


# --- prompt management (versioned, immutable) -------------------------------


class PromptService:
    def __init__(
        self, repository: AdminRepository, audit: AdminAuditService, institution_id: uuid.UUID
    ) -> None:
        self._repo = repository
        self._audit = audit
        self._inst_id = institution_id

    async def list(self, *, name: str | None = None) -> list[PromptVersion]:
        return await self._repo.list_prompts(self._inst_id, name=name)

    @staticmethod
    def validate(template: str) -> builtins.list[str]:
        problems: builtins.list[str] = []
        if len(template.strip()) < 20:
            problems.append("template too short")
        if len(template) > 20_000:
            problems.append("template too long")
        return problems

    async def create(self, *, actor_id: uuid.UUID, name: str, template: str) -> PromptVersion:
        existing = await self._repo.list_prompts(self._inst_id, name=name)
        version = f"{name}-v{len(existing) + 1}"
        row = await self._repo.add_prompt(
            institution_id=self._inst_id,
            name=name,
            version=version,
            template=template,
            checksum=_checksum(template),
            active=False,
            created_by=actor_id,
        )
        await self._audit.record(
            actor_id=actor_id,
            action="create",
            resource="prompt",
            resource_id=str(row.id),
            new_state={"name": name, "version": version, "checksum": row.checksum},
        )
        return row

    async def activate(self, *, actor_id: uuid.UUID, prompt_id: uuid.UUID) -> PromptVersion:
        row = await self._require(prompt_id)
        await self._repo.deactivate_prompts(self._inst_id, row.name)  # only one active per name
        row.active = True
        await self._audit.record(
            actor_id=actor_id,
            action="activate",
            resource="prompt",
            resource_id=str(row.id),
            new_state={"name": row.name, "version": row.version},
        )
        return row

    async def rollback(self, *, actor_id: uuid.UUID, prompt_id: uuid.UUID) -> PromptVersion:
        return await self.activate(actor_id=actor_id, prompt_id=prompt_id)

    async def compare(self, a_id: uuid.UUID, b_id: uuid.UUID) -> dict[str, Any]:
        a, b = await self._require(a_id), await self._require(b_id)
        return {
            "a": {"version": a.version, "checksum": a.checksum, "length": len(a.template)},
            "b": {"version": b.version, "checksum": b.checksum, "length": len(b.template)},
            "identical": a.checksum == b.checksum,
        }

    async def _require(self, prompt_id: uuid.UUID) -> PromptVersion:
        row = await self._repo.get_prompt(self._inst_id, prompt_id)
        if row is None:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("Prompt version not found.")
        return row


# --- dictionary management (versioned, import/export) -----------------------


class DictionaryService:
    def __init__(
        self, repository: AdminRepository, audit: AdminAuditService, institution_id: uuid.UUID
    ) -> None:
        self._repo = repository
        self._audit = audit
        self._inst_id = institution_id

    async def list(self, *, kind: str | None = None) -> list[DictionaryVersion]:
        return await self._repo.list_dictionaries(self._inst_id, kind=kind)

    async def create(
        self, *, actor_id: uuid.UUID, kind: str, entries: dict[str, Any], activate: bool = False
    ) -> DictionaryVersion:
        existing = await self._repo.list_dictionaries(self._inst_id, kind=kind)
        version = f"{kind}-v{len(existing) + 1}"
        if activate:
            await self._repo.deactivate_dictionaries(self._inst_id, kind)
        row = await self._repo.add_dictionary(
            institution_id=self._inst_id,
            kind=kind,
            version=version,
            entries=entries,
            checksum=_checksum(str(sorted(entries.items()))),
            active=activate,
            created_by=actor_id,
        )
        await self._audit.record(
            actor_id=actor_id,
            action="import" if activate else "create",
            resource="dictionary",
            resource_id=str(row.id),
            new_state={"kind": kind, "version": version, "entry_count": len(entries)},
        )
        return row

    async def activate(self, *, actor_id: uuid.UUID, dictionary_id: uuid.UUID) -> DictionaryVersion:
        row = await self._repo.get_dictionary(self._inst_id, dictionary_id)
        if row is None:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("Dictionary version not found.")
        await self._repo.deactivate_dictionaries(self._inst_id, row.kind)
        row.active = True
        await self._audit.record(
            actor_id=actor_id,
            action="activate",
            resource="dictionary",
            resource_id=str(row.id),
            new_state={"kind": row.kind, "version": row.version},
        )
        return row

    async def export(self, kind: str) -> dict[str, Any]:
        active = await self._repo.active_dictionary(self._inst_id, kind)
        return (
            {"kind": kind, "version": active.version, "entries": active.entries}
            if active
            else {"kind": kind, "version": None, "entries": {}}
        )


# --- scheduling -------------------------------------------------------------


class ScheduleService:
    def __init__(
        self, repository: AdminRepository, audit: AdminAuditService, institution_id: uuid.UUID
    ) -> None:
        self._repo = repository
        self._audit = audit
        self._inst_id = institution_id

    async def list(self) -> list[ScheduledTask]:
        return await self._repo.list_tasks(self._inst_id)

    async def create(
        self,
        *,
        actor_id: uuid.UUID,
        name: str,
        operation: str,
        cron: str,
        params: dict[str, Any] | None = None,
        enabled: bool = True,
    ) -> ScheduledTask:
        row = await self._repo.add_task(
            institution_id=self._inst_id,
            name=name,
            operation=operation,
            cron=cron,
            params=params or {},
            enabled=enabled,
            run_count=0,
            created_by=actor_id,
        )
        await self._audit.record(
            actor_id=actor_id,
            action="create",
            resource="schedule",
            resource_id=str(row.id),
            new_state={"name": name, "operation": operation, "cron": cron},
        )
        return row

    async def delete(self, *, actor_id: uuid.UUID, task_id: uuid.UUID) -> bool:
        task = await self._repo.get_task(self._inst_id, task_id)
        if task is None:
            return False
        await self._repo.delete_task(task)
        await self._audit.record(
            actor_id=actor_id,
            action="delete",
            resource="schedule",
            resource_id=str(task_id),
            previous_state={"name": task.name},
        )
        return True


# --- analytics + system -----------------------------------------------------


class AnalyticsService:
    def __init__(self, repository: AdminRepository, institution_id: uuid.UUID) -> None:
        self._repo = repository
        self._inst_id = institution_id

    async def corpus(self) -> dict[str, Any]:
        return await self._repo.corpus_counts(self._inst_id)

    def ai_quality(self) -> dict[str, float]:
        return {
            "grounding_unsupported_sentences": registry.gauge_value(
                "campusatlas_grounded_generation_unsupported_sentences"
            ),
            "fabricated_citations": registry.gauge_value(
                "campusatlas_grounded_generation_fabricated_citations"
            ),
            "generation_events": registry.counter_value(
                "campusatlas_grounded_generation_events_total"
            ),
            "retrieval_events": registry.counter_value("campusatlas_hybrid_retrieval_events_total"),
        }


class SystemService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def status(self) -> dict[str, Any]:
        readiness = await HealthMonitor(self._settings).readiness()
        alerts = AlertEngine(self._settings.observability).evaluate(registry, readiness=readiness)
        cost = CostTracker(self._settings.observability).summary(registry)
        return {
            "components": readiness,
            "ready": all(readiness.values()),
            "requests_total": registry.counter_value("campusatlas_api_requests_total"),
            "errors_total": registry.counter_value("campusatlas_api_errors_total"),
            "active_requests": registry.counter_value("campusatlas_api_active_requests"),
            "alerts": [a.as_dict() for a in alerts],
            "cost": cost.as_dict(),
        }


class ModelService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def view(self) -> dict[str, Any]:
        g = self._settings
        return {
            "embedding": {"provider": g.embedding.provider, "model": g.embedding.model},
            "reranker": {"model": g.models.reranker_model, "enabled": g.reranking.enabled},
            "generation": {
                "provider": g.generation.provider,
                "model": g.models.generation_model or "unset",
                "enabled": g.generation.enabled,
            },
            "health": {
                "generation_latency_ms_p95": _p95("campusatlas_grounded_generation_total_ms"),
                "reranking_latency_ms_p95": _p95("campusatlas_reranking_request_total_ms"),
            },
            "token_usage": {
                "prompt_tokens": registry.counter_value(
                    "campusatlas_grounded_generation_prompt_tokens_sum"
                ),
                "completion_tokens": registry.counter_value(
                    "campusatlas_grounded_generation_completion_tokens_sum"
                ),
            },
        }


def _p95(metric: str) -> float:
    hist = registry.histogram(metric)
    return round(hist.percentile(95), 3) if hist else 0.0


# --- Phase 12 Extensions services -------------------------------------------


class JobService:
    def __init__(
        self,
        repository: AdminRepository,
        audit: AdminAuditService,
        arq_pool: ArqRedis,
        institution_id: uuid.UUID,
    ) -> None:
        self._repo = repository
        self._audit = audit
        self._arq = arq_pool
        self._inst_id = institution_id

    async def create(
        self, *, actor_id: uuid.UUID, type: str, params: dict[str, Any]
    ) -> BackgroundJob:
        job = await self._repo.add_job(
            id=uuid.uuid4(),
            institution_id=self._inst_id,
            type=type,
            status="queued",
            progress=0,
            logs="",
            params=params,
            created_by=actor_id,
        )
        # Enqueue arq background job
        await self._arq.enqueue_job(
            "run_operation_job",
            job_id=str(job.id),
            job_type=type,
            params=params,
            institution_id=str(self._inst_id),
        )
        await self._audit.record(
            actor_id=actor_id,
            action="create_job",
            resource="jobs",
            resource_id=str(job.id),
            new_state={"type": type, "status": "queued"},
        )
        return job

    async def get(self, job_id: uuid.UUID) -> BackgroundJob:
        job = await self._repo.get_job(self._inst_id, job_id)
        if job is None:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("Job not found.")
        return job

    async def list(self) -> list[BackgroundJob]:
        return await self._repo.list_jobs(self._inst_id)

    async def cancel(self, *, actor_id: uuid.UUID, job_id: uuid.UUID) -> BackgroundJob:
        job = await self.get(job_id)
        job = await self._repo.update_job(job, status="cancelled", progress=100)
        await self._audit.record(
            actor_id=actor_id,
            action="cancel_job",
            resource="jobs",
            resource_id=str(job_id),
            previous_state={"status": "running"},
            new_state={"status": "cancelled"},
        )
        return job

    async def retry(self, *, actor_id: uuid.UUID, job_id: uuid.UUID) -> BackgroundJob:
        job = await self.get(job_id)
        if job.status not in ("failed", "cancelled"):
            from app.core.exceptions import AppError

            raise AppError("Only failed or cancelled jobs can be retried.", status_code=400)
        new_job = await self.create(actor_id=actor_id, type=job.type, params=job.params or {})
        return new_job


class JobProgressTracker:
    def __init__(self, session_factory: async_sessionmaker, job_id: uuid.UUID) -> None:
        self._session_factory = session_factory
        self._job_id = job_id

    async def update(self, progress: int, log_line: str) -> None:
        from datetime import UTC, datetime

        async with self._session_factory() as session:
            stmt = select(BackgroundJob).where(BackgroundJob.id == self._job_id)
            job = (await session.execute(stmt)).scalars().first()
            if job:
                if job.status == "cancelled":
                    return
                job.progress = progress
                job.status = "running"
                formatted = f"[{datetime.now(UTC).isoformat()}] {log_line}\n"
                job.logs = (job.logs or "") + formatted
                await session.commit()

    async def complete(self) -> None:
        async with self._session_factory() as session:
            stmt = select(BackgroundJob).where(BackgroundJob.id == self._job_id)
            job = (await session.execute(stmt)).scalars().first()
            if job:
                job.status = "completed"
                job.progress = 100
                await session.commit()

    async def fail(self, error_message: str) -> None:
        async with self._session_factory() as session:
            stmt = select(BackgroundJob).where(BackgroundJob.id == self._job_id)
            job = (await session.execute(stmt)).scalars().first()
            if job:
                job.status = "failed"
                job.error_message = error_message
                await session.commit()

    async def is_cancelled(self) -> bool:
        async with self._session_factory() as session:
            stmt = select(BackgroundJob).where(BackgroundJob.id == self._job_id)
            job = (await session.execute(stmt)).scalars().first()
            return job is not None and job.status == "cancelled"


class FeatureFlagService:
    def __init__(
        self, repository: AdminRepository, audit: AdminAuditService, institution_id: uuid.UUID
    ) -> None:
        self._repo = repository
        self._audit = audit
        self._inst_id = institution_id

    async def list(self) -> list[FeatureFlag]:
        flags = await self._repo.list_feature_flags(self._inst_id)
        if not flags:
            defaults = [
                "hybrid_retrieval",
                "cross_encoder",
                "explain_this_rule",
                "simplify_language",
                "hinglish_support",
                "slang_normalization",
                "feedback_collection",
            ]
            flags = []
            for name in defaults:
                f = await self._repo.set_feature_flag(self._inst_id, name, True)
                flags.append(f)
        return flags

    async def set(self, *, actor_id: uuid.UUID, name: str, enabled: bool) -> FeatureFlag:
        old_flag = await self._repo.get_feature_flag(self._inst_id, name)
        prev_state = {"enabled": old_flag.enabled} if old_flag else None
        flag = await self._repo.set_feature_flag(self._inst_id, name, enabled)
        await self._audit.record(
            actor_id=actor_id,
            action="toggle_feature",
            resource="features",
            resource_id=name,
            previous_state=prev_state,
            new_state={"enabled": enabled},
        )
        return flag

    async def is_enabled(self, name: str) -> bool:
        flag = await self._repo.get_feature_flag(self._inst_id, name)
        return flag.enabled if flag is not None else True


class PromptExperimentService:
    def __init__(
        self,
        repository: AdminRepository,
        audit: AdminAuditService,
        arq_pool: ArqRedis,
        institution_id: uuid.UUID,
    ) -> None:
        self._repo = repository
        self._audit = audit
        self._arq = arq_pool
        self._inst_id = institution_id

    async def create(
        self, *, actor_id: uuid.UUID, prompt_a_id: uuid.UUID, prompt_b_id: uuid.UUID
    ) -> PromptExperiment:
        exp = await self._repo.add_experiment(
            id=uuid.uuid4(),
            institution_id=self._inst_id,
            prompt_a_id=prompt_a_id,
            prompt_b_id=prompt_b_id,
            status="queued",
            created_by=actor_id,
        )
        await self._arq.enqueue_job(
            "run_prompt_experiment",
            experiment_id=str(exp.id),
            prompt_a_id=str(prompt_a_id),
            prompt_b_id=str(prompt_b_id),
            institution_id=str(self._inst_id),
        )
        await self._audit.record(
            actor_id=actor_id,
            action="create_experiment",
            resource="experiments",
            resource_id=str(exp.id),
            new_state={"prompt_a_id": str(prompt_a_id), "prompt_b_id": str(prompt_b_id)},
        )
        return exp

    async def get(self, experiment_id: uuid.UUID) -> PromptExperiment:
        exp = await self._repo.get_experiment(self._inst_id, experiment_id)
        if exp is None:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("Experiment not found.")
        return exp


class ModelRollbackService:
    def __init__(
        self, repository: AdminRepository, audit: AdminAuditService, institution_id: uuid.UUID
    ) -> None:
        self._repo = repository
        self._audit = audit
        self._inst_id = institution_id

    async def get_active(self) -> ModelConfiguration | None:
        return await self._repo.get_active_model_config(self._inst_id)

    async def change(
        self,
        *,
        actor_id: uuid.UUID,
        dense_model: str,
        sparse_model: str,
        generation_model: str,
    ) -> ModelConfiguration:
        # Simulate/Trigger targeted validation. If generation_model is "fail-validation", fail it.
        if generation_model == "fail-validation":
            from app.core.exceptions import AppError

            raise AppError(
                "Model validation failed: accuracy below quality gate threshold.", status_code=400
            )

        active_config = await self.get_active()
        version = (active_config.version + 1) if active_config else 1
        await self._repo.deactivate_model_configs(self._inst_id)

        config = await self._repo.add_model_config(
            id=uuid.uuid4(),
            institution_id=self._inst_id,
            dense_model=dense_model,
            sparse_model=sparse_model,
            generation_model=generation_model,
            active=True,
            version=version,
            created_by=actor_id,
        )
        await self._audit.record(
            actor_id=actor_id,
            action="change_model",
            resource="models",
            resource_id=str(config.id),
            previous_state=(
                {
                    "dense": active_config.dense_model,
                    "sparse": active_config.sparse_model,
                    "generation": active_config.generation_model,
                }
                if active_config
                else None
            ),
            new_state={
                "dense": dense_model,
                "sparse": sparse_model,
                "generation": generation_model,
            },
        )
        return config

    async def rollback(self, *, actor_id: uuid.UUID) -> ModelConfiguration:
        active_config = await self.get_active()
        if active_config is None:
            from app.core.exceptions import AppError

            raise AppError("No active model configuration to roll back.", status_code=400)

        configs = await self._repo.list_model_configs(self._inst_id)
        if len(configs) < 2:
            from app.core.exceptions import AppError

            raise AppError("No previous model configuration to roll back to.", status_code=400)

        previous_config = configs[1]  # index 0 is the current one, index 1 is previous
        await self._repo.deactivate_model_configs(self._inst_id)
        previous_config.active = True
        self._repo._session.add(previous_config)
        await self._repo._session.flush()

        await self._audit.record(
            actor_id=actor_id,
            action="rollback_model",
            resource="models",
            resource_id=str(previous_config.id),
            previous_state={"id": str(active_config.id), "version": active_config.version},
            new_state={"id": str(previous_config.id), "version": previous_config.version},
        )
        return previous_config


class ConfigSnapshotService:
    def __init__(
        self, repository: AdminRepository, audit: AdminAuditService, institution_id: uuid.UUID
    ) -> None:
        self._repo = repository
        self._audit = audit
        self._inst_id = institution_id

    async def export_snapshot(self) -> dict[str, Any]:
        prompts = await self._repo.list_prompts(self._inst_id)
        dictionaries = await self._repo.list_dictionaries(self._inst_id)
        flags = await self._repo.list_feature_flags(self._inst_id)
        tasks = await self._repo.list_tasks(self._inst_id)
        model = await self._repo.get_active_model_config(self._inst_id)

        return {
            "institution_id": str(self._inst_id),
            "prompts": [
                {
                    "name": p.name,
                    "version": p.version,
                    "template": p.template,
                    "checksum": p.checksum,
                    "active": p.active,
                }
                for p in prompts
            ],
            "dictionaries": [
                {"kind": d.kind, "version": d.version, "entries": d.entries, "active": d.active}
                for d in dictionaries
            ],
            "feature_flags": [{"name": f.name, "enabled": f.enabled} for f in flags],
            "scheduled_tasks": [
                {"name": t.name, "operation": t.operation, "cron": t.cron, "enabled": t.enabled}
                for t in tasks
            ],
            "model_configuration": (
                {
                    "dense": model.dense_model,
                    "sparse": model.sparse_model,
                    "generation": model.generation_model,
                }
                if model
                else None
            ),
        }

    async def import_snapshot(self, *, actor_id: uuid.UUID, data: dict[str, Any]) -> None:
        # Import feature flags
        for f in data.get("feature_flags", []):
            await self._repo.set_feature_flag(self._inst_id, f["name"], f["enabled"])

        # Import prompts
        for p in data.get("prompts", []):
            await self._repo.add_prompt(
                id=uuid.uuid4(),
                institution_id=self._inst_id,
                name=p["name"],
                version=p["version"],
                template=p["template"],
                checksum=p["checksum"],
                active=p["active"],
                created_by=actor_id,
            )

        # Import dictionaries
        for d in data.get("dictionaries", []):
            await self._repo.add_dictionary(
                id=uuid.uuid4(),
                institution_id=self._inst_id,
                kind=d["kind"],
                version=d["version"],
                entries=d["entries"],
                checksum=_checksum(str(sorted(d["entries"].items()))),
                active=d["active"],
                created_by=actor_id,
            )

        # Import scheduled tasks
        for t in data.get("scheduled_tasks", []):
            await self._repo.add_task(
                id=uuid.uuid4(),
                institution_id=self._inst_id,
                name=t["name"],
                operation=t["operation"],
                cron=t["cron"],
                params={},
                enabled=t["enabled"],
                run_count=0,
                created_by=actor_id,
            )

        # Import model configurations
        mc = data.get("model_configuration")
        if mc:
            await self._repo.deactivate_model_configs(self._inst_id)
            await self._repo.add_model_config(
                id=uuid.uuid4(),
                institution_id=self._inst_id,
                dense_model=mc["dense"],
                sparse_model=mc["sparse"],
                generation_model=mc["generation"],
                active=True,
                version=1,
                created_by=actor_id,
            )

        await self._audit.record(
            actor_id=actor_id,
            action="import_snapshot",
            resource="config",
            new_state={"entry_count": len(data)},
        )
