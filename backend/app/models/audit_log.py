"""AuditLog model — append-only governance audit trail (docs/04 §1.4).

Immutable by design: the audit repository exposes only create/read, never
update/delete, and there is no `updated_at`. Every governance action writes a
row here in the same transaction as the action itself (docs/03 §5).
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON as SA_JSON
from sqlalchemy import Enum, ForeignKey, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import AuditAction

if TYPE_CHECKING:
    from app.models.user import User

# JSONB on Postgres (production), portable JSON elsewhere (SQLite tests).
_JSON_TYPE = SA_JSON().with_variant(JSONB(), "postgresql")


class AuditLog(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "audit_log"

    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    action: Mapped[AuditAction] = mapped_column(
        Enum(AuditAction, name="audit_action", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        index=True,
    )
    # `document_id` or `document_version_id` (docs/04 §1.4). Polymorphic target;
    # its type is recorded in `event_metadata["target_type"]`.
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)

    # Column name is `metadata` (docs/04) — the Python attribute is renamed
    # because `metadata` is reserved on SQLAlchemy declarative classes.
    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", _JSON_TYPE, nullable=False, default=dict
    )

    actor: Mapped[User | None] = relationship(back_populates="audit_entries", lazy="raise")
