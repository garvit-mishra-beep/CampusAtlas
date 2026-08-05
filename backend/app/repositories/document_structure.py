"""DocumentStructure repository — persistence for normalized parse results.

Persistence only (brief §18): no parsing, no normalization, no business rules.
Translates between the `NormalizedDocument` domain object and its split storage
(metadata column vs body column), so callers deal only in `NormalizedDocument`.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.normalized import DocumentMetadata, NormalizedDocument, PageInfo, Section
from app.models.document_structure import DocumentStructure


class DocumentStructureRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_version_id(self, version_id: uuid.UUID) -> DocumentStructure | None:
        result = await self._session.execute(
            select(DocumentStructure).where(DocumentStructure.document_version_id == version_id)
        )
        return result.scalar_one_or_none()

    async def upsert(
        self,
        *,
        document_version_id: uuid.UUID,
        normalized: NormalizedDocument,
        parse_duration_ms: int | None,
        normalize_duration_ms: int | None,
    ) -> DocumentStructure:
        """Create or replace the structure row for a version. Re-processing a
        version overwrites its previous structure (idempotent) without ever
        touching the raw file (brief §17)."""

        existing = await self.get_by_version_id(document_version_id)
        # Body = everything except the document-level metadata (stored apart).
        content = {
            "schema_version": normalized.schema_version,
            "pages": [p.model_dump(mode="json") for p in normalized.pages],
            "sections": [s.model_dump(mode="json") for s in normalized.sections],
            "parser_name": normalized.parser_name,
            "parser_version": normalized.parser_version,
            "ocr_used": normalized.ocr_used,
        }
        metadata = normalized.metadata.model_dump(mode="json")

        values = {
            "schema_version": normalized.schema_version,
            "parser_name": normalized.parser_name,
            "parser_version": normalized.parser_version,
            "ocr_used": normalized.ocr_used,
            "page_count": normalized.page_count,
            "section_count": normalized.section_count,
            "table_count": normalized.table_count,
            "heading_count": normalized.heading_count,
            "paragraph_count": normalized.paragraph_count,
            "parse_duration_ms": parse_duration_ms,
            "normalize_duration_ms": normalize_duration_ms,
            "document_metadata": metadata,
            "content": content,
        }

        if existing is None:
            structure = DocumentStructure(document_version_id=document_version_id, **values)
            self._session.add(structure)
        else:
            for key, value in values.items():
                setattr(existing, key, value)
            structure = existing
        await self._session.flush()
        return structure

    @staticmethod
    def to_normalized(structure: DocumentStructure) -> NormalizedDocument:
        """Reconstruct the `NormalizedDocument` from its split storage."""

        content = structure.content
        return NormalizedDocument(
            schema_version=structure.schema_version,
            metadata=DocumentMetadata.model_validate(structure.document_metadata),
            pages=[PageInfo.model_validate(p) for p in content.get("pages", [])],
            sections=[Section.model_validate(s) for s in content.get("sections", [])],
            parser_name=structure.parser_name,
            parser_version=structure.parser_version,
            ocr_used=structure.ocr_used,
        )
