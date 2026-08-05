"""RerankingRepository — infrastructure access for the reranker (brief §11).

Two read-only jobs, no business logic:

* **Governance revalidation** — of a candidate set, which chunks STILL pass
  governance now. Delegates to the single governed query
  (`RetrievalRepository.load_governed`) so reranking and retrieval can never
  disagree about what "active" means (brief §8, rule #3).
* **Document titles** — the titles needed to build the scoring passage
  (`preparation.build_passage`, brief §3), fetched in one query so preparation
  never triggers a lazy relationship load.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.models.document import Document
from app.repositories.retrieval import RetrievalRepository
from app.retrieval.types import RetrievalFilterSpec


class RerankingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._retrieval = RetrievalRepository(session)

    async def load_governed(
        self, chunk_ids: list[uuid.UUID], spec: RetrievalFilterSpec
    ) -> dict[uuid.UUID, Chunk]:
        """Of `chunk_ids`, those that still pass governance now, loaded."""
        return await self._retrieval.load_governed(chunk_ids, spec)

    async def load_document_titles(self, document_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        """Map each document id to its title, for passage construction."""
        if not document_ids:
            return {}
        stmt = select(Document.id, Document.title).where(Document.id.in_(document_ids))
        rows = (await self._session.execute(stmt)).all()
        return {row[0]: row[1] for row in rows}
