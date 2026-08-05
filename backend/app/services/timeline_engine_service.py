from __future__ import annotations

import uuid
from typing import Any
from sqlalchemy import select
from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_version import DocumentVersion

class PolicyTimelineEngine:
    def __init__(self, session: Any) -> None:
        self._session = session

    async def get_policy_timeline(self, document_id: uuid.UUID, section_path: str | None = None) -> list[dict[str, Any]]:
        # Reconstruct policy chronological history by effective date
        stmt_versions = select(DocumentVersion).where(
            DocumentVersion.document_id == document_id
        ).order_by(DocumentVersion.effective_date.asc())
        res_v = await self._session.execute(stmt_versions)
        versions = res_v.scalars().all()

        timeline = []
        for v in versions:
            stmt_c = select(Chunk).where(Chunk.document_version_id == v.id)
            if section_path:
                stmt_c = stmt_c.where(Chunk.section_path == section_path)
            stmt_c = stmt_c.order_by(Chunk.chunk_index.asc())
            res_c = await self._session.execute(stmt_c)
            chunks = res_c.scalars().all()

            timeline.append({
                "version_number": v.version_number,
                "lifecycle_status": v.lifecycle_status.value if hasattr(v.lifecycle_status, "value") else v.lifecycle_status,
                "effective_date": v.effective_date.isoformat() if v.effective_date else None,
                "chunks": [{
                    "id": str(c.id),
                    "section_path": c.section_path,
                    "section_heading": c.section_heading,
                    "content": c.content,
                } for c in chunks]
            })

        return timeline
