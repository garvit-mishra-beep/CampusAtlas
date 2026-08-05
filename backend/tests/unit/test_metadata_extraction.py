"""MetadataExtractionService tests (brief §5) — no DB needed."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.ingestion.normalized import DocumentMetadata, NormalizedDocument, PageInfo
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.enums import SourceType
from app.services.metadata_extraction_service import MetadataExtractionService


def _document() -> Document:
    return Document(
        title="Attendance Policy",
        source_type=SourceType.POLICY,
        priority_tier=2,
        institution_id=uuid.uuid4(),
        department="Registrar",
        language="en",
        created_by=uuid.uuid4(),
    )


def _version(filename: str = "policy.pdf") -> DocumentVersion:
    return DocumentVersion(original_filename=filename)


def test_parser_metadata_wins_when_present() -> None:
    normalized = NormalizedDocument(
        metadata=DocumentMetadata(
            title="Parsed Title",
            author="Registrar Office",
            language="fr",
            creation_date=datetime(2025, 1, 1, tzinfo=UTC),
            page_count=12,
        ),
        pages=[PageInfo(page_number=1)],
    )
    meta = MetadataExtractionService().extract(normalized, document=_document(), version=_version())
    assert meta.title == "Parsed Title"
    assert meta.author == "Registrar Office"
    assert meta.language == "fr"
    assert meta.page_count == 12


def test_governance_fills_gaps() -> None:
    doc = _document()
    normalized = NormalizedDocument(pages=[PageInfo(page_number=1), PageInfo(page_number=2)])
    meta = MetadataExtractionService().extract(normalized, document=doc, version=_version())
    assert meta.title == "Attendance Policy"  # from governance
    assert meta.language == "en"
    assert meta.department == "Registrar"
    assert meta.institution == str(doc.institution_id)
    assert meta.document_type == "policy"
    assert meta.page_count == 2  # derived from parsed pages


def test_title_falls_back_to_filename_stem() -> None:
    doc = _document()
    doc.title = ""
    normalized = NormalizedDocument()
    meta = MetadataExtractionService().extract(
        normalized, document=doc, version=_version("2025-circular.pdf")
    )
    assert meta.title == "2025-circular"
