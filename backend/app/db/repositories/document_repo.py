"""Document repository — async CRUD against Postgres.

Encapsulates all SQL touching the documents table so the API layer doesn't
write SQL.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Document, DocumentStatus


@dataclass
class CorpusStats:
    total: int
    by_tier: dict[int, int]
    by_department: dict[str, int]
    by_status: dict[str, int]
    last_indexed_at: Optional[datetime]
    failed_count: int


class DocumentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        *,
        filename: str,
        checksum: str,
        file_size: int,
        tier_level: int,
        department: str,
        uploaded_by: UUID,
        storage_path: Optional[str] = None,
    ) -> Document:
        doc = Document(
            id=uuid.uuid4(),
            filename=filename,
            checksum=checksum,
            file_size=file_size,
            tier_level=tier_level,
            department=department,
            uploaded_by=uploaded_by,
            status=DocumentStatus.PENDING,
            storage_path=storage_path,
        )
        self.db.add(doc)
        await self.db.commit()
        await self.db.refresh(doc)
        return doc

    async def get(self, document_id: UUID) -> Optional[Document]:
        result = await self.db.execute(
            select(Document).where(Document.id == document_id)
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        *,
        department: Optional[str] = None,
        tier_level: Optional[int] = None,
        status: Optional[DocumentStatus] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Document], int]:
        stmt = select(Document)
        count_stmt = select(func.count(Document.id))

        if department is not None:
            stmt = stmt.where(Document.department == department)
            count_stmt = count_stmt.where(Document.department == department)
        if tier_level is not None:
            stmt = stmt.where(Document.tier_level == tier_level)
            count_stmt = count_stmt.where(Document.tier_level == tier_level)
        if status is not None:
            stmt = stmt.where(Document.status == status)
            count_stmt = count_stmt.where(Document.status == status)

        total = (await self.db.execute(count_stmt)).scalar_one()
        stmt = (
            stmt.order_by(Document.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self.db.execute(stmt)
        items = list(result.scalars().all())
        return items, total

    async def update_status(
        self,
        document_id: UUID,
        status: DocumentStatus,
        *,
        progress_message: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> None:
        values: dict = {"status": status}
        if progress_message is not None:
            values["progress_message"] = progress_message
        if error_message is not None:
            values["error_message"] = error_message
        await self.db.execute(
            update(Document).where(Document.id == document_id).values(**values)
        )
        await self.db.commit()

    async def mark_indexed(
        self,
        document_id: UUID,
        *,
        chunk_count: int,
        embedding_model_version: str,
    ) -> None:
        await self.db.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(
                status=DocumentStatus.INDEXED,
                chunk_count=chunk_count,
                embedding_model_version=embedding_model_version,
                indexed_at=datetime.utcnow(),
                progress_message="Indexed",
                error_message=None,
            )
        )
        await self.db.commit()

    async def mark_failed(
        self,
        document_id: UUID,
        *,
        error_message: str,
    ) -> None:
        await self.db.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(
                status=DocumentStatus.FAILED,
                error_message=error_message,
                progress_message="Failed",
            )
        )
        await self.db.commit()

    async def delete(self, document_id: UUID) -> None:
        from sqlalchemy import delete
        await self.db.execute(delete(Document).where(Document.id == document_id))
        await self.db.commit()

    async def get_stats(self) -> CorpusStats:
        total = (await self.db.execute(select(func.count(Document.id)))).scalar_one() or 0

        by_tier_rows = await self.db.execute(
            select(Document.tier_level, func.count(Document.id))
            .group_by(Document.tier_level)
        )
        by_tier = {int(tier or 0): count for tier, count in by_tier_rows.all()}

        by_dept_rows = await self.db.execute(
            select(Document.department, func.count(Document.id))
            .where(Document.department.isnot(None))
            .group_by(Document.department)
        )
        by_department = {dept: count for dept, count in by_dept_rows.all()}

        by_status_rows = await self.db.execute(
            select(Document.status, func.count(Document.id)).group_by(Document.status)
        )
        by_status = {
            (s.value if hasattr(s, "value") else str(s)): count
            for s, count in by_status_rows.all()
        }

        last_indexed = await self.db.execute(
            select(func.max(Document.indexed_at))
        )
        last_indexed_at = last_indexed.scalar_one()

        failed = by_status.get(DocumentStatus.FAILED.value, 0)

        return CorpusStats(
            total=total,
            by_tier=by_tier,
            by_department=by_department,
            by_status=by_status,
            last_indexed_at=last_indexed_at,
            failed_count=failed,
        )
