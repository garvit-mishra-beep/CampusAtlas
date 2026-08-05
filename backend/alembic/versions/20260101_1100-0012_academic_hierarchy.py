"""academic hierarchy tables

Revision ID: 0012_academic_hierarchy
Revises: 0011_iam_roles
Create Date: 2026-01-01 11:00:00
"""

from __future__ import annotations

from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op

revision: str = "0012_academic_hierarchy"
down_revision: str | None = "0011_iam_roles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

def upgrade() -> None:
    # 1. Add unique constraint uq_users_id_institution to users table
    op.create_unique_constraint("uq_users_id_institution", "users", ["id", "institution_id"])

    # 2. Create institutions table
    op.create_table(
        "institutions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("short_name", sa.String(length=50), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name="pk_institutions"),
        sa.UniqueConstraint("code", name="uq_institutions_code"),
    )
    op.create_index("ix_institutions_code", "institutions", ["code"], unique=True)

    # 3. Create departments table
    op.create_table(
        "departments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.PrimaryKeyConstraint("id", name="pk_departments"),
        sa.ForeignKeyConstraint(
            ["institution_id"],
            ["institutions.id"],
            name="fk_departments_institution_id_institutions",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("institution_id", "code", name="uq_department_institution_code"),
        sa.UniqueConstraint("id", "institution_id", name="uq_department_id_institution"),
    )
    op.create_index("ix_departments_code", "departments", ["code"])

    # 4. Create semesters table
    op.create_table(
        "semesters",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.PrimaryKeyConstraint("id", name="pk_semesters"),
        sa.ForeignKeyConstraint(
            ["department_id", "institution_id"],
            ["departments.id", "departments.institution_id"],
            name="fk_semesters_department_inst",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("id", "department_id", "institution_id", name="uq_semester_id_dept_inst"),
    )

    # 5. Create subjects table
    op.create_table(
        "subjects",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("semester_id", sa.Uuid(), nullable=False),
        sa.Column("subject_code", sa.String(length=50), nullable=False),
        sa.Column("subject_name", sa.String(length=255), nullable=False),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.PrimaryKeyConstraint("id", name="pk_subjects"),
        sa.ForeignKeyConstraint(
            ["semester_id", "department_id", "institution_id"],
            ["semesters.id", "semesters.department_id", "semesters.institution_id"],
            name="fk_subjects_semester_dept_inst",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("department_id", "subject_code", name="uq_subject_department_code"),
        sa.UniqueConstraint("id", "institution_id", name="uq_subject_id_institution"),
    )
    op.create_index("ix_subjects_subject_code", "subjects", ["subject_code"])

    # 6. Create teacher_assignments table
    op.create_table(
        "teacher_assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("teacher_id", sa.Uuid(), nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_by", sa.Uuid(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.PrimaryKeyConstraint("id", name="pk_teacher_assignments"),
        sa.ForeignKeyConstraint(
            ["subject_id", "institution_id"],
            ["subjects.id", "subjects.institution_id"],
            name="fk_teacher_assignments_subject_inst",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["teacher_id", "institution_id"],
            ["users.id", "users.institution_id"],
            name="fk_teacher_assignments_teacher_inst",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by"],
            ["users.id"],
            name="fk_teacher_assignments_assigned_by_users",
            ondelete="RESTRICT",
        ),
    )
    # Teacher active assignments index (partial unique index)
    op.create_index(
        "uq_teacher_active_assignment",
        "teacher_assignments",
        ["teacher_id", "subject_id"],
        unique=True,
        postgresql_where=sa.text("active = true"),
    )

    # 7. Create assignment_history table
    op.create_table(
        "assignment_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("assignment_id", sa.Uuid(), nullable=True),
        sa.Column("teacher_id", sa.Uuid(), nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name="pk_assignment_history"),
        sa.ForeignKeyConstraint(
            ["institution_id"],
            ["institutions.id"],
            name="fk_assignment_history_institution_id_institutions",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assignment_id"],
            ["teacher_assignments.id"],
            name="fk_assignment_history_assignment_id_assignments",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["teacher_id"],
            ["users.id"],
            name="fk_assignment_history_teacher_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["subject_id"],
            ["subjects.id"],
            name="fk_assignment_history_subject_id_subjects",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name="fk_assignment_history_actor_id_users",
            ondelete="RESTRICT",
        ),
    )

def downgrade() -> None:
    op.drop_table("assignment_history")
    op.drop_index("uq_teacher_active_assignment", table_name="teacher_assignments")
    op.drop_table("teacher_assignments")
    op.drop_index("ix_subjects_subject_code", table_name="subjects")
    op.drop_table("subjects")
    op.drop_table("semesters")
    op.drop_index("ix_departments_code", table_name="departments")
    op.drop_table("departments")
    op.drop_index("ix_institutions_code", table_name="institutions")
    op.drop_table("institutions")
    op.drop_constraint("uq_users_id_institution", "users", type_="unique")
