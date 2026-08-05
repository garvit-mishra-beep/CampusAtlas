"""Learning Artifact Registry — persistence models.

The single source of truth for every generated learning artifact. Rows are
immutable in their *identity* (version is a content hash); only lifecycle/status
and evaluation fields mutate, and every lifecycle move is recorded append-only in
`learning_artifact_events`. Governance is inherited from the source document
versions referenced in `source_document_version_ids`.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import JSON as SA_JSON
from sqlalchemy import Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy import Uuid as SA_Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

_JSON = SA_JSON().with_variant(JSONB(), "postgresql")


class LearningArtifact(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "learning_artifacts"
    __table_args__ = (
        UniqueConstraint("logical_key", "version", name="uq_learning_artifact_logical_version"),
    )

    # identity & versioning
    logical_key: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    artifact_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    corpus_version: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    generator_version: Mapped[str] = mapped_column(String(64), nullable=False)
    evaluation_version: Mapped[str] = mapped_column(String(64), nullable=False, default="")

    # scoping / grouping
    institution_id: Mapped[uuid.UUID] = mapped_column(SA_Uuid, nullable=False, index=True)

    # quality
    grounding_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    citation_coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # learning metadata (denormalised for filtering; full copy in learning_metadata)
    difficulty: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    bloom: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    course: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    subject: Mapped[str | None] = mapped_column(String(128), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(128), nullable=True)
    topic: Mapped[str | None] = mapped_column(String(256), nullable=True, index=True)
    concept: Mapped[str | None] = mapped_column(String(256), nullable=True)

    # provenance & governance inheritance
    source_chunk_ids: Mapped[list[Any]] = mapped_column(_JSON, nullable=False, default=list)
    source_document_version_ids: Mapped[list[Any]] = mapped_column(
        _JSON, nullable=False, default=list
    )
    citation_ids: Mapped[list[Any]] = mapped_column(_JSON, nullable=False, default=list)

    # content & metadata
    payload: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False, default=dict)
    generation_metadata: Mapped[dict[str, Any] | None] = mapped_column(_JSON, nullable=True)
    learning_metadata: Mapped[dict[str, Any] | None] = mapped_column(_JSON, nullable=True)
    observability_metadata: Mapped[dict[str, Any] | None] = mapped_column(_JSON, nullable=True)

    # lifecycle / status / evaluation
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending", index=True)
    lifecycle_state: Mapped[str] = mapped_column(
        String(24), nullable=False, default="draft", index=True
    )
    evaluation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    evaluation_result: Mapped[dict[str, Any] | None] = mapped_column(_JSON, nullable=True)


class LearningArtifactEvent(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Append-only record of a lifecycle/status transition (auditable, immutable)."""

    __tablename__ = "learning_artifact_events"

    artifact_id: Mapped[uuid.UUID] = mapped_column(
        SA_Uuid, ForeignKey("learning_artifacts.id"), nullable=False, index=True
    )
    from_state: Mapped[str | None] = mapped_column(String(24), nullable=True)
    to_state: Mapped[str] = mapped_column(String(24), nullable=False)
    action: Mapped[str] = mapped_column(String(48), nullable=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(SA_Uuid, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
