"""ChunkDocumentService tests — the corpus orchestrator (brief §12, §15, §16)."""

from __future__ import annotations

import pytest
from app.chunking.errors import ChunkingError, NoChunksProducedError
from app.core.config import get_settings
from app.ingestion.normalized import NormalizedDocument, PageInfo, Paragraph, Section
from app.models.enums import ChunkType
from app.repositories.chunk import ChunkRepository
from app.repositories.document_structure import DocumentStructureRepository
from app.services.chunk_document_service import ChunkDocumentService

from tests.chunking_fixtures import regulation_document
from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


async def _seed(db_session, admin_user, normalized: NormalizedDocument):
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    await DocumentStructureRepository(db_session).upsert(
        document_version_id=version.id,
        normalized=normalized,
        parse_duration_ms=1,
        normalize_duration_ms=1,
    )
    return doc, version


def _service(db_session) -> ChunkDocumentService:
    return ChunkDocumentService(db_session, settings=get_settings())


async def test_chunks_are_persisted_with_types(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user, regulation_document())
    count = await _service(db_session).chunk_version(version.id)

    chunks = await ChunkRepository(db_session).list_by_version(version.id)
    assert count == len(chunks) > 0
    types = {c.chunk_type for c in chunks}
    assert ChunkType.TABLE in types
    assert ChunkType.LIST in types
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


async def test_every_chunk_inherits_governance_metadata(db_session, admin_user) -> None:
    doc, version = await _seed(db_session, admin_user, regulation_document())
    await _service(db_session).chunk_version(version.id)

    for chunk in await ChunkRepository(db_session).list_by_version(version.id):
        assert chunk.document_id == doc.id
        assert chunk.document_version_id == version.id
        assert chunk.institution_id == doc.institution_id
        assert chunk.language == doc.language
        assert chunk.source_priority == doc.priority_tier
        # Compared naive: SQLite drops tzinfo on read-back (Postgres keeps it).
        assert chunk.effective_date.replace(tzinfo=None) == version.effective_date.replace(
            tzinfo=None
        )
        assert chunk.lifecycle_status_at_ingest is version.lifecycle_status
        assert chunk.content_hash and len(chunk.content_hash) == 64
        assert chunk.char_count > 0 and chunk.token_estimate > 0


async def test_citation_integrity_is_persisted(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, regulation_document())
    await _service(db_session).chunk_version(version.id)

    chunks = await ChunkRepository(db_session).list_by_version(version.id)
    for chunk in chunks:
        assert chunk.section_path
        assert chunk.end_element >= chunk.start_element
        if chunk.page_start is not None:
            assert chunk.page_end >= chunk.page_start

    attendance = next(c for c in chunks if c.section_path == "1.1")
    assert attendance.heading_path == ["Examination Rules", "Attendance"]
    assert attendance.parent_section == "1"
    # The rule chunk carries the cross-reference it makes.
    rule_chunk = next(c for c in chunks if "4.1" in c.references_section)
    assert rule_chunk.section_path == "1.1"


async def test_rule_and_exception_persisted_together(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, regulation_document())
    await _service(db_session).chunk_version(version.id)

    chunks = await ChunkRepository(db_session).list_by_version(version.id)
    combined = next(c for c in chunks if "75% attendance" in c.content)
    assert "Except in cases of documented medical leave" in combined.content


async def test_parent_child_graph_persisted(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, regulation_document())
    await _service(db_session).chunk_version(version.id)

    repo = ChunkRepository(db_session)
    chunks = await repo.list_by_version(version.id)
    root = next(c for c in chunks if c.section_path == "1")
    assert root.parent_chunk_id is None
    children = await repo.get_children(root.id)
    assert children and all(c.section_path == "1.1" for c in children)


async def test_structured_content_survives_persistence(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, regulation_document())
    await _service(db_session).chunk_version(version.id)

    chunks = await ChunkRepository(db_session).list_by_version(version.id)
    table = next(c for c in chunks if c.chunk_type is ChunkType.TABLE)
    assert table.structured_content["headers"] == ["Course", "Min%"]
    assert table.structured_content["rows"] == [["Math", "75"], ["Physics", "80"]]

    listing = next(c for c in chunks if c.chunk_type is ChunkType.LIST)
    assert listing.structured_content["ordered"] is True
    assert listing.structured_content["items"][0]["children"][0]["text"]


async def test_rechunking_replaces_the_corpus(db_session, admin_user) -> None:
    _, version = await _seed(db_session, admin_user, regulation_document())
    service = _service(db_session)

    first = await service.chunk_version(version.id)
    second = await service.chunk_version(version.id)
    assert first == second
    assert await ChunkRepository(db_session).count_for_version(version.id) == second


async def test_unknown_version_raises_not_found(db_session) -> None:
    import uuid as _uuid

    from app.core.exceptions import NotFoundError

    with pytest.raises(NotFoundError):
        await _service(db_session).chunk_version(_uuid.uuid4())


async def test_missing_structure_raises_chunking_error(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    with pytest.raises(ChunkingError):
        await _service(db_session).chunk_version(version.id)


async def test_no_valid_chunks_raises(db_session, admin_user) -> None:
    tiny = NormalizedDocument(
        pages=[PageInfo(page_number=1)],
        sections=[
            Section(
                section_path="1",
                heading_text=None,
                level=0,
                elements=[Paragraph(reading_order=1, page_number=1, text="hi")],
            )
        ],
    )
    _, version = await _seed(db_session, admin_user, tiny)
    with pytest.raises(NoChunksProducedError):
        await _service(db_session).chunk_version(version.id)
