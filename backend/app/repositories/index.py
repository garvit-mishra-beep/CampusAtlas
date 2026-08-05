"""Index repository — the full-text side of the semantic index (brief §14).

`chunks.search_vector` is a Postgres GENERATED column (migration 0006): the
database recomputes it from the row on every write, so it can never disagree
with `content`. There is therefore nothing to *build* here — only to *verify*.

On non-Postgres dialects (the SQLite test database) the column exists but is not
generated. Verification is skipped there rather than faked; the real behaviour is
covered by a Postgres-only test.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.chunk import Chunk

_logger = get_logger(__name__)

_POSTGRES = "postgresql"


class IndexRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @property
    def supports_fts(self) -> bool:
        return self._session.get_bind().dialect.name == _POSTGRES

    async def find_chunks_missing_search_vector(self, version_id: uuid.UUID) -> list[uuid.UUID]:
        """Chunk ids whose generated tsvector is absent — always empty on a
        healthy Postgres, since the column is GENERATED ALWAYS."""

        if not self.supports_fts:
            _logger.debug(
                "full-text verification skipped: dialect has no tsvector",
                extra={"document_version_id": str(version_id)},
            )
            return []

        result = await self._session.execute(
            select(Chunk.id).where(
                Chunk.document_version_id == version_id,
                Chunk.search_vector.is_(None),
            )
        )
        return list(result.scalars().all())
