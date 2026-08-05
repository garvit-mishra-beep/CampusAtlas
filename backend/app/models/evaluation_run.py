"""EvaluationRun model — an immutable, versioned evaluation record (Phase 9).

Append-only (CreatedAtMixin, no update): a stored run is never mutated, so metric
tampering is evident (brief §23, rule #2, #8). The full machine-readable report is
kept as JSON alongside a content hash and the headline gate metrics for fast
history/regression queries.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON as SA_JSON
from sqlalchemy import Boolean, Float, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin

_JSON_TYPE = SA_JSON().with_variant(JSONB(), "postgresql")


class EvaluationRun(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "evaluation_runs"

    dataset_name: Mapped[str] = mapped_column(String(255), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(String(32), nullable=False)
    build_label: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    case_count: Mapped[int] = mapped_column(Integer, nullable=False)

    governance_accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    hallucination_rate: Mapped[float] = mapped_column(Float, nullable=False)
    citation_accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    explainability_coverage: Mapped[float] = mapped_column(Float, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)

    report: Mapped[dict[str, Any]] = mapped_column(_JSON_TYPE, nullable=False)
    report_hash: Mapped[str] = mapped_column(String(64), nullable=False)
