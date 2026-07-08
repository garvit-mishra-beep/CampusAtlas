"""SQLAlchemy ORM models."""

from datetime import datetime
from enum import Enum as PyEnum
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class DocumentStatus(str, PyEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    INDEXED = "indexed"
    FAILED = "failed"


class UserRole(str, PyEnum):
    STUDENT = "student"
    STAFF = "staff"
    ADMIN = "admin"


class Document(Base):
    __tablename__ = "documents"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    filename = Column(String(255), nullable=False)
    checksum = Column(String(64), nullable=False, index=True)
    uploaded_by = Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    department = Column(String(100), nullable=True)
    tier_level = Column(Integer, nullable=True)
    status = Column(
        Enum(DocumentStatus, name="documentstatus", native_enum=False),
        default=DocumentStatus.PENDING,
        nullable=False,
        index=True,
    )
    storage_path = Column(String(500), nullable=True)
    file_size = Column(Integer, nullable=True)
    progress_message = Column(String(255), nullable=True)
    error_message = Column(Text, nullable=True)
    chunk_count = Column(Integer, nullable=True)
    indexed_at = Column(DateTime(timezone=True), nullable=True)
    embedding_model_version = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<Document(id={self.id}, filename='{self.filename}', status='{self.status}')>"


class User(Base):
    __tablename__ = "users"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    username = Column(String(64), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(
        Enum(UserRole, name="userrole", native_enum=False),
        default=UserRole.STUDENT,
        nullable=False,
    )
    max_tier_level = Column(Integer, default=3, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return f"<User(id={self.id}, username='{self.username}', role='{self.role}')>"


class AuditLog(Base):
    """Append-only audit log for admin actions."""

    __tablename__ = "audit_log"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    actor_id = Column(PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    action = Column(String(64), nullable=False, index=True)
    target_type = Column(String(32), nullable=True)
    target_id = Column(String(64), nullable=True)
    payload = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


# Indexes
Index("ix_documents_status_created_at", Document.status, Document.created_at)
Index("ix_documents_department_tier", Document.department, Document.tier_level)
