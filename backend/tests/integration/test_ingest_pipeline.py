"""IngestDocumentService pipeline tests (brief §2, §15, §16) — with a fake parser.

Covers the orchestration end-to-end without the heavy Docling stack: status
transitions, structure persistence, metadata separation, and typed failures.
"""

from __future__ import annotations

import pytest
from app.core.config import get_settings
from app.ingestion.errors import EmptyDocumentError, InsufficientTextError, StorageDownloadError
from app.ingestion.normalized import NormalizedDocument
from app.models.enums import ProcessingStatus
from app.repositories.chunk import ChunkRepository
from app.repositories.document_structure import DocumentStructureRepository
from app.repositories.document_version import DocumentVersionRepository
from app.services.ingest_document_service import IngestDocumentService

from tests.conftest import FakeParser
from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


def _settings():
    return get_settings()


def _service(session, fake_storage, parser):
    return IngestDocumentService(
        session, storage_client=fake_storage, settings=_settings(), parser=parser
    )


async def _seed_version(db_session, admin_user, fake_storage, *, content=b"%PDF-1.4 data"):
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    fake_storage.put_bytes(_settings().storage.bucket, version.file_path, content)
    return version


async def test_successful_ingest_persists_structure_and_corpus(
    db_session, admin_user, fake_storage
) -> None:
    version = await _seed_version(db_session, admin_user, fake_storage)

    structure = await _service(db_session, fake_storage, FakeParser()).ingest(version.id)

    assert structure.table_count == 1
    assert structure.paragraph_count == 1
    assert structure.page_count == 1

    refreshed = await DocumentVersionRepository(db_session).get_by_id(version.id)
    # Ingestion now ends at READY_FOR_EMBEDDING (Phase 3C brief §16).
    assert refreshed.processing_status is ProcessingStatus.READY_FOR_EMBEDDING
    assert refreshed.processing_error is None

    stored = await DocumentStructureRepository(db_session).get_by_version_id(version.id)
    assert stored is not None
    # Metadata is stored apart from the body (brief §5).
    assert stored.document_metadata["document_type"] == "policy"
    assert "sections" in stored.content

    # Phase 3C: the same job now also builds the corpus (brief §16).
    chunks = await ChunkRepository(db_session).list_by_version(version.id)
    assert chunks, "ingestion must produce a corpus before READY_FOR_EMBEDDING"
    assert all(c.document_version_id == version.id for c in chunks)
    assert all(c.section_path and c.content_hash for c in chunks)


async def test_structure_roundtrips_to_normalized(db_session, admin_user, fake_storage) -> None:
    version = await _seed_version(db_session, admin_user, fake_storage)
    await _service(db_session, fake_storage, FakeParser()).ingest(version.id)

    repo = DocumentStructureRepository(db_session)
    stored = await repo.get_by_version_id(version.id)
    normalized = repo.to_normalized(stored)
    assert isinstance(normalized, NormalizedDocument)
    assert normalized.table_count == 1
    assert normalized.sections[0].section_path == "1"  # path assigned in normalization


async def test_empty_document_raises_empty_error(db_session, admin_user, fake_storage) -> None:
    version = await _seed_version(db_session, admin_user, fake_storage)
    parser = FakeParser(document=NormalizedDocument(pages=[], sections=[]))
    with pytest.raises(EmptyDocumentError):
        await _service(db_session, fake_storage, parser).ingest(version.id)


async def test_near_empty_document_raises_insufficient_text(
    db_session, admin_user, fake_storage
) -> None:
    from app.ingestion.normalized import PageInfo, Paragraph, Section

    version = await _seed_version(db_session, admin_user, fake_storage)
    tiny = NormalizedDocument(
        pages=[PageInfo(page_number=1)],
        sections=[
            Section(
                section_path="",
                heading_text=None,
                level=0,
                elements=[Paragraph(reading_order=1, page_number=1, text="hi")],
            )
        ],
    )
    parser = FakeParser(document=tiny)
    with pytest.raises(InsufficientTextError):
        await _service(db_session, fake_storage, parser).ingest(version.id)


async def test_missing_file_raises_transient_download_error(
    db_session, admin_user, fake_storage
) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    # No bytes seeded → download fails.
    with pytest.raises(StorageDownloadError) as exc_info:
        await _service(db_session, fake_storage, FakeParser()).ingest(version.id)
    assert exc_info.value.transient is True


async def test_mark_failed_records_reason(db_session, admin_user, fake_storage) -> None:
    version = await _seed_version(db_session, admin_user, fake_storage)
    service = _service(db_session, fake_storage, FakeParser())
    await service.mark_failed(version.id, EmptyDocumentError("no text at all"))

    refreshed = await DocumentVersionRepository(db_session).get_by_id(version.id)
    assert refreshed.processing_status is ProcessingStatus.FAILED
    assert refreshed.processing_error == "empty_document: no text at all"
