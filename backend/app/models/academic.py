"""Academic Hierarchy & Teacher-Subject Assignment models.

Defines the normalized tables and relationships representing the canonical academic
structure for CampusAtlas.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.user import User


class Institution(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Platform tenant, i.e. a university or college."""

    __tablename__ = "institutions"

    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    short_name: Mapped[str] = mapped_column(String(50), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    departments: Mapped[list[Department]] = relationship(
        back_populates="institution",
        lazy="raise",
        cascade="all, delete-orphan",
    )


class Department(UUIDPrimaryKeyMixin, Base):
    """Academic departments within an institution."""

    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("institution_id", "code", name="uq_department_institution_code"),
        UniqueConstraint("id", "institution_id", name="uq_department_id_institution"),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    institution: Mapped[Institution] = relationship(back_populates="departments", lazy="raise")
    semesters: Mapped[list[Semester]] = relationship(
        back_populates="department",
        lazy="raise",
        cascade="all, delete-orphan",
    )


class Semester(UUIDPrimaryKeyMixin, Base):
    """Academic semesters under departments."""

    __tablename__ = "semesters"
    __table_args__ = (
        ForeignKeyConstraint(
            ["department_id", "institution_id"],
            ["departments.id", "departments.institution_id"],
            name="fk_semesters_department_inst",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "department_id", "institution_id", name="uq_semester_id_dept_inst"),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    department_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    department: Mapped[Department] = relationship(back_populates="semesters", lazy="raise")
    subjects: Mapped[list[Subject]] = relationship(
        back_populates="semester",
        lazy="raise",
        cascade="all, delete-orphan",
    )


class Subject(UUIDPrimaryKeyMixin, Base):
    """Course subjects taught under a semester/department."""

    __tablename__ = "subjects"
    __table_args__ = (
        ForeignKeyConstraint(
            ["semester_id", "department_id", "institution_id"],
            ["semesters.id", "semesters.department_id", "semesters.institution_id"],
            name="fk_subjects_semester_dept_inst",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("department_id", "subject_code", name="uq_subject_department_code"),
        UniqueConstraint("id", "institution_id", name="uq_subject_id_institution"),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    department_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    semester_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    subject_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    subject_name: Mapped[str] = mapped_column(String(255), nullable=False)
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    semester: Mapped[Semester] = relationship(back_populates="subjects", lazy="raise")
    assignments: Mapped[list[TeacherAssignment]] = relationship(
        back_populates="subject",
        lazy="raise",
        cascade="all, delete-orphan",
    )


class TeacherAssignment(UUIDPrimaryKeyMixin, Base):
    """Links teachers to specific subjects within their institution."""

    __tablename__ = "teacher_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["subject_id", "institution_id"],
            ["subjects.id", "subjects.institution_id"],
            name="fk_teacher_assignments_subject_inst",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["teacher_id", "institution_id"],
            ["users.id", "users.institution_id"],
            name="fk_teacher_assignments_teacher_inst",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_teacher_active_assignment",
            "teacher_id",
            "subject_id",
            unique=True,
            postgresql_where=text("active = true"),
            sqlite_where=text("active = 1"),
        ),
    )

    institution_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    teacher_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    assigned_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    subject: Mapped[Subject] = relationship(back_populates="assignments", lazy="raise")
    teacher: Mapped[User] = relationship(
        foreign_keys=[teacher_id],
        lazy="raise",
    )
    assigner: Mapped[User] = relationship(
        foreign_keys=[assigned_by],
        lazy="raise",
    )


class AssignmentHistory(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Append-only historical audit trail for teacher subject assignments."""

    __tablename__ = "assignment_history"

    institution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("teacher_assignments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    teacher_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)

    institution: Mapped[Institution] = relationship(lazy="raise")
    assignment: Mapped[TeacherAssignment | None] = relationship(lazy="raise")
    teacher: Mapped[User] = relationship(foreign_keys=[teacher_id], lazy="raise")
    subject: Mapped[Subject] = relationship(lazy="raise")
    actor: Mapped[User] = relationship(foreign_keys=[actor_id], lazy="raise")
