"""document governance schema (users, documents, document_versions, audit_log)

Implements docs/04_DATABASE.md §1 (minus `chunks`, which is deferred to the
ingestion/embeddings phase). Reversible; named constraints, indexes, foreign
keys, and the partial unique `one_active_version_per_document` index included.

Revision ID: 0002_document_governance
Revises: 0001_enable_pgvector
Create Date: 2026-01-01 01:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0002_document_governance"
down_revision: str | None = "0001_enable_pgvector"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Enum types (values match app.models.enums / docs/04).
user_role = postgresql.ENUM("student", "faculty", "admin", name="user_role", create_type=False)
source_type = postgresql.ENUM(
    "regulation",
    "policy",
    "circular",
    "notice",
    "fee_schedule",
    "dept_admin_notice",
    name="source_type",
    create_type=False,
)
lifecycle_status = postgresql.ENUM(
    "draft", "active", "superseded", "retired", name="lifecycle_status", create_type=False
)
audit_action = postgresql.ENUM(
    "document_created",
    "version_created",
    "version_published",
    "version_superseded",
    "version_retired",
    name="audit_action",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    # checkfirst needs a live query; disable it in offline (--sql) mode.
    checkfirst = not context.is_offline_mode()
    for enum in (user_role, source_type, lifecycle_status, audit_action):
        enum.create(bind, checkfirst=checkfirst)

    # --- users ---
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("role", user_role, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # --- documents ---
    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("source_type", source_type, nullable=False),
        sa.Column("priority_tier", sa.Integer(), nullable=False),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("department", sa.String(length=255), nullable=True),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_documents"),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_documents_created_by_users", ondelete="RESTRICT"
        ),
        sa.CheckConstraint(
            "priority_tier BETWEEN 1 AND 5", name="ck_documents_priority_tier_range"
        ),
    )
    op.create_index("ix_documents_source_type", "documents", ["source_type"])
    op.create_index("ix_documents_institution_id", "documents", ["institution_id"])
    op.create_index("ix_documents_created_by", "documents", ["created_by"])

    # --- document_versions ---
    op.create_table(
        "document_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("lifecycle_status", lifecycle_status, nullable=False),
        sa.Column("effective_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("publication_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("file_path", sa.String(length=1024), nullable=False),
        sa.Column("original_filename", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=255), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("superseded_by", sa.Uuid(), nullable=True),
        sa.Column("uploaded_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_document_versions"),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_document_versions_document_id_documents",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["superseded_by"],
            ["document_versions.id"],
            name="fk_document_versions_superseded_by_document_versions",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"],
            ["users.id"],
            name="fk_document_versions_uploaded_by_users",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("document_id", "version_number", name="document_version_number"),
        sa.CheckConstraint(
            "version_number > 0", name="ck_document_versions_version_number_positive"
        ),
    )
    op.create_index("ix_document_versions_document_id", "document_versions", ["document_id"])
    op.create_index(
        "ix_document_versions_lifecycle_status", "document_versions", ["lifecycle_status"]
    )
    op.create_index("ix_document_versions_uploaded_by", "document_versions", ["uploaded_by"])
    # Partial unique index — at most one active version per document (docs/04 §1.2).
    op.create_index(
        "one_active_version_per_document",
        "document_versions",
        ["document_id"],
        unique=True,
        postgresql_where=sa.text("lifecycle_status = 'active'"),
    )

    # --- audit_log ---
    op.create_table(
        "audit_log",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("action", audit_action, nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("metadata", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_audit_log"),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_audit_log_actor_id_users", ondelete="RESTRICT"
        ),
    )
    op.create_index("ix_audit_log_actor_id", "audit_log", ["actor_id"])
    op.create_index("ix_audit_log_action", "audit_log", ["action"])
    op.create_index("ix_audit_log_target_id", "audit_log", ["target_id"])


def downgrade() -> None:
    op.drop_table("audit_log")
    op.drop_index("one_active_version_per_document", table_name="document_versions")
    op.drop_table("document_versions")
    op.drop_table("documents")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    bind = op.get_bind()
    checkfirst = not context.is_offline_mode()
    for enum in (audit_action, lifecycle_status, source_type, user_role):
        enum.drop(bind, checkfirst=checkfirst)
