"""Document repository — persistence for `Document`."""

from __future__ import annotations

import uuid

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.repositories.pagination import CursorKey, Page, clamp_limit


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, document: Document) -> Document:
        self._session.add(document)
        await self._session.flush()
        return document

    async def get_by_id(self, document_id: uuid.UUID) -> Document | None:
        return await self._session.get(Document, document_id)

    async def list_page(
        self, *, limit: int | None = None, cursor: str | None = None
    ) -> Page[Document]:
        """Cursor-paginated document listing, newest first (docs/02 §6)."""

        size = clamp_limit(limit)
        stmt = select(Document).order_by(Document.created_at.desc(), Document.id.desc())

        if cursor is not None:
            key = CursorKey.decode(cursor)
            # Keyset: strictly "older" than the last item on the previous page.
            # Explicit OR form (portable across dialects, unlike row-value tuples).
            stmt = stmt.where(
                or_(
                    Document.created_at < key.created_at,
                    and_(Document.created_at == key.created_at, Document.id < key.id),
                )
            )

        # Fetch one extra row to detect whether a further page exists.
        result = await self._session.execute(stmt.limit(size + 1))
        rows = list(result.scalars().all())

        next_cursor: str | None = None
        if len(rows) > size:
            rows = rows[:size]
            last = rows[-1]
            next_cursor = CursorKey(created_at=last.created_at, id=last.id).encode()

        return Page(items=rows, next_cursor=next_cursor)
