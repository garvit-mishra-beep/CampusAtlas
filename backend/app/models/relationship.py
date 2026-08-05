from __future__ import annotations

from datetime import datetime
import uuid
from typing import Any

from sqlalchemy import (
    DateTime,
    String,
    Uuid,
    JSON as SA_JSON,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin

_JSON_TYPE = SA_JSON().with_variant(JSONB(), "postgresql")

class KnowledgeGraphEdge(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "knowledge_graph_edges"

    relationship_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)

    # Polymorphic source node reference
    source_node_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    source_node_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)

    # Polymorphic target node reference
    target_node_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    target_node_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)

    # Metadata
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(_JSON_TYPE, nullable=True)
