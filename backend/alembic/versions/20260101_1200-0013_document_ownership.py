"""document ownership columns

Revision ID: 0013_document_ownership
Revises: 0012_academic_hierarchy
Create Date: 2026-01-01 12:00:00
"""

from __future__ import annotations

from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op

revision: str = "0013_document_ownership"
down_revision: str | None = "0012_academic_hierarchy"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Alter audit_log.actor_id to be nullable (SQLite batch compatible)
    with op.batch_alter_table("audit_log") as batch_op:
        batch_op.alter_column("actor_id", existing_type=sa.Uuid(), nullable=True)

    # 2. Add new columns to documents table
    op.add_column("documents", sa.Column("department_id", sa.Uuid(), nullable=True))
    op.add_column("documents", sa.Column("semester_id", sa.Uuid(), nullable=True))
    op.add_column("documents", sa.Column("subject_id", sa.Uuid(), nullable=True))
    op.add_column("documents", sa.Column("uploaded_by", sa.Uuid(), nullable=True))
    op.add_column("documents", sa.Column("uploaded_by_role", sa.String(length=50), nullable=True))
    op.add_column("documents", sa.Column("teacher_assignment_id", sa.Uuid(), nullable=True))
    op.add_column("documents", sa.Column("updated_by", sa.Uuid(), nullable=True))
    op.add_column("documents", sa.Column("ownership_timestamp", sa.DateTime(timezone=True), nullable=True))

    # 3. Add Foreign Key constraints to documents
    with op.batch_alter_table("documents") as batch_op:
        batch_op.create_foreign_key(
            "fk_documents_institution_id_institutions",
            "institutions",
            ["institution_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_documents_department_id_departments",
            "departments",
            ["department_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_documents_semester_id_semesters",
            "semesters",
            ["semester_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_documents_subject_id_subjects",
            "subjects",
            ["subject_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_documents_uploaded_by_users",
            "users",
            ["uploaded_by"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_documents_teacher_assignment_id_teacher_assignments",
            "teacher_assignments",
            ["teacher_assignment_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            "fk_documents_updated_by_users",
            "users",
            ["updated_by"],
            ["id"],
            ondelete="RESTRICT",
        )


def downgrade() -> None:
    # Remove foreign keys and drop columns
    with op.batch_alter_table("documents") as batch_op:
        batch_op.drop_constraint("fk_documents_updated_by_users", type_="foreignkey")
        batch_op.drop_constraint("fk_documents_teacher_assignment_id_teacher_assignments", type_="foreignkey")
        batch_op.drop_constraint("fk_documents_uploaded_by_users", type_="foreignkey")
        batch_op.drop_constraint("fk_documents_subject_id_subjects", type_="foreignkey")
        batch_op.drop_constraint("fk_documents_semester_id_semesters", type_="foreignkey")
        batch_op.drop_constraint("fk_documents_department_id_departments", type_="foreignkey")
        batch_op.drop_constraint("fk_documents_institution_id_institutions", type_="foreignkey")
        
        batch_op.drop_column("ownership_timestamp")
        batch_op.drop_column("updated_by")
        batch_op.drop_column("teacher_assignment_id")
        batch_op.drop_column("uploaded_by_role")
        batch_op.drop_column("uploaded_by")
        batch_op.drop_column("subject_id")
        batch_op.drop_column("semester_id")
        batch_op.drop_column("department_id")

    with op.batch_alter_table("audit_log") as batch_op:
        batch_op.alter_column("actor_id", existing_type=sa.Uuid(), nullable=False)
