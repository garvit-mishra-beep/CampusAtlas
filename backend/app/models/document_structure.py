"""DocumentStructure — the persisted, normalized representation of a version.

One row per successfully-parsed `DocumentVersion` (1:1). Stores the parsed
`NormalizedDocument` and its provenance, kept entirely separate from the raw
file in object storage (brief §17: "Store normalized output separately from raw
files. Never overwrite raw files.").

Metadata is stored apart from body text (brief §5): `document_metadata` (JSONB)
holds document-level metadata; `content` (JSONB) holds the body (pages +
section tree). Summary counts are real columns so metrics/queries don't have to
crack open the JSON. The raw NormalizedDocument round-trips through
app.repositories.document_structure.

Body-in-JSONB rather than an object-storage blob is a deliberate V1 choice
(ADR-001 single store, TRD §2 simplicity) — the repository is the only thing
that knows where the body lives, so a later phase can offload it without
touching any caller.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON as SA_JSON
from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.document_version import DocumentVersion

# JSONB on Postgres (production), portable JSON on SQLite (tests).
_JSON_TYPE = SA_JSON().with_variant(JSONB(), "postgresql")


class DocumentStructure(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "document_structures"

    document_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,  # 1:1 with the version
        index=True,
    )
    # NormalizedDocument schema version that produced this row (forward-compat).
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)

    # --- provenance (brief §1 replaceable parser) ---
    parser_name: Mapped[str] = mapped_column(String(64), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(64), nullable=False)
    ocr_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # --- summary counts (brief §21 logging, §22 metrics) ---
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    section_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    table_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    heading_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    paragraph_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # --- durations (brief §22 metrics) ---
    parse_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    normalize_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # --- payload: metadata kept separate from body (brief §5) ---
    document_metadata: Mapped[dict[str, Any]] = mapped_column(
        _JSON_TYPE, nullable=False, default=dict
    )
    content: Mapped[dict[str, Any]] = mapped_column(_JSON_TYPE, nullable=False, default=dict)

    version: Mapped[DocumentVersion] = relationship(back_populates="structure", lazy="raise")
