"""User model.

docs/04_DATABASE.md references `users` via foreign keys (`created_by`,
`uploaded_by`, `actor_id`) but does not define the table — this is the minimal
model needed to satisfy those FKs and gate governance write-access by role
(docs/02_TRD.md §6). Full auth/provisioning arrives in the auth phase.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.audit_log import AuditLog
    from app.models.document import Document
    from app.models.document_version import DocumentVersion


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("id", "institution_id", name="uq_users_id_institution"),
    )

    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        nullable=False,
        index=True,
        default=uuid.UUID("11111111-1111-1111-1111-111111111111"),
    )

    # Reverse relationships. lazy="raise" surfaces accidental lazy IO (illegal in
    # async) as a clear error; repositories eager-load what they need instead.
    documents_created: Mapped[list[Document]] = relationship(
        back_populates="creator",
        foreign_keys="Document.created_by",
        lazy="raise",
    )
    versions_uploaded: Mapped[list[DocumentVersion]] = relationship(
        back_populates="uploader",
        foreign_keys="DocumentVersion.uploaded_by",
        lazy="raise",
    )
    audit_entries: Mapped[list[AuditLog]] = relationship(
        back_populates="actor",
        lazy="raise",
    )

    @property
    def is_admin(self) -> bool:
        return self.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN)
