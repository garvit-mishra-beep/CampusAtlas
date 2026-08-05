"""Document model — the logical, permanent institutional document.

A `Document` is identity + governance metadata (PRD §7-8, docs/04 §1.1). It is
never overwritten; its *versions* change over time (see `DocumentVersion`).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import SourceType

if TYPE_CHECKING:
    from app.models.academic import Department, Institution, Semester, Subject, TeacherAssignment
    from app.models.document_version import DocumentVersion
    from app.models.user import User


class Document(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "priority_tier BETWEEN 1 AND 5", name="priority_tier_range"
        ),  # PRD §8 hierarchy 1-5
    )

    title: Mapped[str] = mapped_column(String(512), nullable=False)
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, name="source_type", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        index=True,
    )
    # Explicitly stored (not derived) per docs/04 §1.1 / §2.
    priority_tier: Mapped[int] = mapped_column(nullable=False)
    # Tenancy & academic ownership columns
    institution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    semester_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    uploaded_by_role: Mapped[str] = mapped_column(String(50), nullable=False)
    teacher_assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("teacher_assignments.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    ownership_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Nullable: only meaningful for departmental administrative notices. Legacy field.
    department: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # ISO 639-1 code; BGE-M3 is multilingual so language is stored, not assumed.
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="en")

    # Relationships
    institution_rel: Mapped[Institution] = relationship(foreign_keys=[institution_id], lazy="raise")
    department_rel: Mapped[Department | None] = relationship(foreign_keys=[department_id], lazy="raise")
    semester_rel: Mapped[Semester | None] = relationship(foreign_keys=[semester_id], lazy="raise")
    subject_rel: Mapped[Subject | None] = relationship(foreign_keys=[subject_id], lazy="raise")
    uploader: Mapped[User] = relationship(foreign_keys=[uploaded_by], lazy="raise")
    assignment_rel: Mapped[TeacherAssignment | None] = relationship(
        foreign_keys=[teacher_assignment_id], lazy="raise"
    )
    creator: Mapped[User] = relationship(
        back_populates="documents_created",
        foreign_keys=[created_by],
        lazy="raise",
    )
    updater: Mapped[User | None] = relationship(foreign_keys=[updated_by], lazy="raise")

    versions: Mapped[list[DocumentVersion]] = relationship(
        back_populates="document",
        foreign_keys="DocumentVersion.document_id",
        cascade="all, delete-orphan",
        order_by="DocumentVersion.version_number",
        lazy="raise",
    )
