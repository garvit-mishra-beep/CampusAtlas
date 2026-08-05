"""DocumentVersion repository — persistence for `DocumentVersion`."""

from __future__ import annotations

import uuid

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document_version import DocumentVersion
from app.models.enums import LifecycleStatus
from app.repositories.pagination import CursorKey, Page, clamp_limit


class DocumentVersionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, version: DocumentVersion) -> DocumentVersion:
        self._session.add(version)
        await self._session.flush()
        return version

    async def flush(self) -> None:
        """Force pending changes to the DB so constraint violations surface now
        (used to order supersede-before-activate and to catch the partial unique
        index before commit)."""
        await self._session.flush()

    async def get_by_id(self, version_id: uuid.UUID) -> DocumentVersion | None:
        return await self._session.get(DocumentVersion, version_id)

    async def list_by_document(self, document_id: uuid.UUID) -> list[DocumentVersion]:
        result = await self._session.execute(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == document_id)
            .order_by(DocumentVersion.version_number)
        )
        return list(result.scalars().all())

    async def get_active_version(self, document_id: uuid.UUID) -> DocumentVersion | None:
        """The single active version of a document, if any (docs/04 §3.2)."""
        result = await self._session.execute(
            select(DocumentVersion).where(
                DocumentVersion.document_id == document_id,
                DocumentVersion.lifecycle_status == LifecycleStatus.ACTIVE,
            )
        )
        return result.scalar_one_or_none()

    async def get_max_version_number(self, document_id: uuid.UUID) -> int:
        """Highest version number for a document (0 if none) — for assigning the
        next monotonic version number."""
        result = await self._session.execute(
            select(func.coalesce(func.max(DocumentVersion.version_number), 0)).where(
                DocumentVersion.document_id == document_id
            )
        )
        return int(result.scalar_one())

    async def get_by_checksum(self, checksum: str) -> DocumentVersion | None:
        """Any existing version with this SHA-256, anywhere in the system —
        used for global duplicate-upload detection (Phase 3A brief §5)."""
        result = await self._session.execute(
            select(DocumentVersion).where(DocumentVersion.checksum == checksum)
        )
        return result.scalars().first()

    async def list_uploads_page(
        self, *, limit: int | None = None, cursor: str | None = None
    ) -> Page[DocumentVersion]:
        """Cursor-paginated listing of every version ("upload"), newest first,
        across all documents — backs `GET /api/v1/uploads`."""

        size = clamp_limit(limit)
        stmt = select(DocumentVersion).order_by(
            DocumentVersion.created_at.desc(), DocumentVersion.id.desc()
        )

        if cursor is not None:
            key = CursorKey.decode(cursor)
            stmt = stmt.where(
                or_(
                    DocumentVersion.created_at < key.created_at,
                    and_(
                        DocumentVersion.created_at == key.created_at,
                        DocumentVersion.id < key.id,
                    ),
                )
            )

        result = await self._session.execute(stmt.limit(size + 1))
        rows = list(result.scalars().all())

        next_cursor: str | None = None
        if len(rows) > size:
            rows = rows[:size]
            last = rows[-1]
            next_cursor = CursorKey(created_at=last.created_at, id=last.id).encode()

        return Page(items=rows, next_cursor=next_cursor)

    async def delete(self, version: DocumentVersion) -> None:
        await self._session.delete(version)
        await self._session.flush()
