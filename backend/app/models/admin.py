"""Operations & Administration models (Phase 12 Extensions).

Immutable-by-design stores for the admin platform: an admin audit trail, user
feedback, versioned prompt/dictionary snapshots, and scheduled-task definitions.
Admin audit, feedback, prompt versions, and dictionary versions are append-only.
This module also declares BackgroundJob, FeatureFlag, PromptExperiment, and
ModelConfiguration models.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import JSON as SA_JSON
from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

_JSON = SA_JSON().with_variant(JSONB(), "postgresql")
_DEFAULT_TENANT = uuid.UUID("11111111-1111-1111-1111-111111111111")


class AdminActionLog(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Immutable record of every administrative action (brief §12, rule #2)."""

    __tablename__ = "admin_action_log"

    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, nullable=False, index=True, default=_DEFAULT_TENANT
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    previous_state: Mapped[dict[str, Any] | None] = mapped_column(_JSON, nullable=True)
    new_state: Mapped[dict[str, Any] | None] = mapped_column(_JSON, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trace_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ok")


class Feedback(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """User feedback on an answer, for admin review (brief §8). Append-only."""

    __tablename__ = "feedback"

    institution_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    feedback_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieved_context: Mapped[dict[str, Any] | None] = mapped_column(_JSON, nullable=True)
    citations: Mapped[list[Any] | None] = mapped_column(_JSON, nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    pipeline_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trace_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


class PromptVersion(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """An immutable prompt template version; `active` flips, never rewrites."""

    __tablename__ = "prompt_versions"

    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, nullable=False, index=True, default=_DEFAULT_TENANT
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    template: Mapped[str] = mapped_column(Text, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)


class DictionaryVersion(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """An immutable dictionary snapshot (synonyms, abbreviations, aliases, …)."""

    __tablename__ = "dictionary_versions"

    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, nullable=False, index=True, default=_DEFAULT_TENANT
    )
    kind: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    entries: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)


class ScheduledTask(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A scheduled operation definition."""

    __tablename__ = "scheduled_tasks"

    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, nullable=False, index=True, default=_DEFAULT_TENANT
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    cron: Mapped[str] = mapped_column(String(64), nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_run_at: Mapped[Any | None] = mapped_column(DateTime(timezone=True), nullable=True)
    run_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)


class BackgroundJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A background operational job trackable by progress, logs, cancel, and retry."""

    __tablename__ = "background_jobs"

    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, nullable=False, index=True, default=_DEFAULT_TENANT
    )
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued", index=True)
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    logs: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    params: Mapped[dict[str, Any] | None] = mapped_column(_JSON, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)


class FeatureFlag(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A feature flag configuration per institution."""

    __tablename__ = "feature_flags"
    __table_args__ = (
        UniqueConstraint("institution_id", "name", name="uq_feature_flags_inst_name"),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, nullable=False, index=True, default=_DEFAULT_TENANT
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class PromptExperiment(UUIDPrimaryKeyMixin, Base):
    """A comparative experiment between Prompt A and Prompt B using evaluation runs."""

    __tablename__ = "prompt_experiments"

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, nullable=False, index=True, default=_DEFAULT_TENANT
    )
    prompt_a_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    prompt_b_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    evaluation_run_a_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    evaluation_run_b_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    results: Mapped[dict[str, Any] | None] = mapped_column(_JSON, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)


class ModelConfiguration(UUIDPrimaryKeyMixin, Base):
    """Model provider setup trackable historically with optional rollback."""

    __tablename__ = "model_configurations"

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, nullable=False, index=True, default=_DEFAULT_TENANT
    )
    dense_model: Mapped[str] = mapped_column(String(128), nullable=False)
    sparse_model: Mapped[str] = mapped_column(String(128), nullable=False)
    generation_model: Mapped[str] = mapped_column(String(128), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
