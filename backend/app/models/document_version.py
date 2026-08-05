"""DocumentVersion model — an immutable, governed version of a document.

Carries the file metadata and lifecycle state (docs/04 §1.2). The critical
governance invariant — at most one `active` version per document — is enforced
at the schema level by a partial unique index, not application logic alone
(docs/04 §1.2, §3.2), so no code path can create two active versions.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import LifecycleStatus, ProcessingStatus

if TYPE_CHECKING:
    from app.models.document import Document
    from app.models.document_structure import DocumentStructure
    from app.models.user import User

# Name kept identical to docs/04 §1.2 so the schema matches the documentation.
ONE_ACTIVE_VERSION_INDEX = "one_active_version_per_document"


class DocumentVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version_number", name="document_version_number"),
        CheckConstraint("version_number > 0", name="version_number_positive"),
        # At most one active version per document — partial unique index.
        # Declared for both Postgres (production) and SQLite (tests) so the
        # invariant is exercised in both.
        Index(
            ONE_ACTIVE_VERSION_INDEX,
            "document_id",
            unique=True,
            postgresql_where=text("lifecycle_status = 'active'"),
            sqlite_where=text("lifecycle_status = 'active'"),
        ),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Monotonically increasing per document; assigned by the service layer.
    version_number: Mapped[int] = mapped_column(nullable=False)
    lifecycle_status: Mapped[LifecycleStatus] = mapped_column(
        Enum(
            LifecycleStatus,
            name="lifecycle_status",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=LifecycleStatus.DRAFT,
        index=True,
    )
    # When the version takes institutional effect (provided at creation).
    effective_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Set by the system on publish; null while draft. Justified nullable.
    publication_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # --- File metadata (the bytes are transferred in the upload phase; this
    # phase records/gov­erns the metadata) ---
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)  # storage key
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)  # brief §3
    mime_type: Mapped[str] = mapped_column(String(255), nullable=False)  # brief §3
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256 hex
    # Bytes on disk in object storage. Not in docs/04's table, but required to
    # validate min/max upload size and to report file size in API responses
    # (Phase 3A brief §3, §12) without re-querying MinIO on every read.
    file_size: Mapped[int] = mapped_column(nullable=False)
    # Operational ingestion status (Phase 3A brief §13) — see ProcessingStatus.
    processing_status: Mapped[ProcessingStatus] = mapped_column(
        Enum(
            ProcessingStatus,
            name="processing_status",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=ProcessingStatus.UPLOADED,
        index=True,
    )
    # Machine/human-readable reason the last processing attempt failed
    # (brief §16 — "Store failure reason. Never silently fail."). Null unless
    # processing_status is FAILED.
    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Docling-extracted text, populated in the ingestion phase. Justified nullable.
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Set when a newer version supersedes this one (docs/04 §1.2). Self-referential.
    superseded_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("document_versions.id", ondelete="SET NULL"), nullable=True
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    document: Mapped[Document] = relationship(
        back_populates="versions",
        foreign_keys=[document_id],
        lazy="raise",
    )
    uploader: Mapped[User] = relationship(
        back_populates="versions_uploaded",
        foreign_keys=[uploaded_by],
        lazy="raise",
    )
    superseded_by_version: Mapped[DocumentVersion | None] = relationship(
        remote_side="DocumentVersion.id",
        foreign_keys=[superseded_by],
        lazy="raise",
    )
    # 1:1 normalized parse result (Phase 3B), populated by the ingestion worker.
    structure: Mapped[DocumentStructure | None] = relationship(
        back_populates="version",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="raise",
    )

    @property
    def is_active(self) -> bool:
        return self.lifecycle_status is LifecycleStatus.ACTIVE

    @property
    def is_retrievable(self) -> bool:
        """Only active versions are retrievable in user-facing answers (PRD §11)."""
        return self.lifecycle_status is LifecycleStatus.ACTIVE
