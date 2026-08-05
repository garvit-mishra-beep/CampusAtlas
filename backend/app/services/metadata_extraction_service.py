"""MetadataExtractionService — assembles document-level metadata (brief §5).

Combines what the parser surfaced (title, author, dates, page count, detected
language) with the governance metadata already known from Phase 2/3A (the
`Document` row: institution, department, source type, declared language,
filename). Parser values win where present; governance values fill the gaps.
The result is stored apart from body text (brief §5).
"""

from __future__ import annotations

from pathlib import PurePosixPath

from app.ingestion.normalized import DocumentMetadata, NormalizedDocument
from app.models.document import Document
from app.models.document_version import DocumentVersion


class MetadataExtractionService:
    def extract(
        self,
        normalized: NormalizedDocument,
        *,
        document: Document,
        version: DocumentVersion,
    ) -> DocumentMetadata:
        parsed = normalized.metadata

        title = parsed.title or document.title or _filename_stem(version.original_filename)
        language = parsed.language or document.language
        page_count = parsed.page_count if parsed.page_count is not None else normalized.page_count

        return DocumentMetadata(
            title=title,
            author=parsed.author,
            department=document.department,
            institution=str(document.institution_id),
            language=language,
            creation_date=parsed.creation_date,
            modified_date=parsed.modified_date,
            page_count=page_count,
            # Governance source type is the authoritative document type here.
            document_type=document.source_type.value,
        )


def _filename_stem(filename: str) -> str:
    return PurePosixPath(filename).stem or filename
