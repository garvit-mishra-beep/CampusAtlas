"""ContextRepository — citation enrichment data access (brief §15).

Data access only. Loads the document title and version number that complete a
`Citation` (brief §11), in one query keyed by version id, so citation building
never triggers a lazy relationship load.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.document_version import DocumentVersion


class ContextRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def load_version_citations(
        self, version_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, tuple[str, int]]:
        """Map each document_version_id to (document_title, version_number)."""
        if not version_ids:
            return {}
        stmt = (
            select(
                DocumentVersion.id,
                Document.title,
                DocumentVersion.version_number,
            )
            .join(Document, DocumentVersion.document_id == Document.id)
            .where(DocumentVersion.id.in_(version_ids))
        )
        rows = (await self._session.execute(stmt)).all()
        return {row[0]: (row[1], row[2]) for row in rows}
