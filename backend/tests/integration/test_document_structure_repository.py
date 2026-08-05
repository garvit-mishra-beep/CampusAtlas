"""DocumentStructureRepository tests (brief §17, §18)."""

from __future__ import annotations

import pytest
from app.repositories.document_structure import DocumentStructureRepository

from tests.conftest import make_normalized_document
from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


async def test_upsert_creates_then_overwrites(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    repo = DocumentStructureRepository(db_session)

    first = await repo.upsert(
        document_version_id=version.id,
        normalized=make_normalized_document(),
        parse_duration_ms=10,
        normalize_duration_ms=2,
    )
    assert first.parse_duration_ms == 10

    # Re-processing overwrites the same row (idempotent), never creating a second.
    second = await repo.upsert(
        document_version_id=version.id,
        normalized=make_normalized_document(text="A different, longer body of text here."),
        parse_duration_ms=99,
        normalize_duration_ms=3,
    )
    assert second.id == first.id
    assert second.parse_duration_ms == 99


async def test_roundtrip_preserves_structure(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    repo = DocumentStructureRepository(db_session)

    await repo.upsert(
        document_version_id=version.id,
        normalized=make_normalized_document(),
        parse_duration_ms=None,
        normalize_duration_ms=None,
    )
    stored = await repo.get_by_version_id(version.id)
    normalized = repo.to_normalized(stored)
    assert normalized.table_count == 1
    assert normalized.parser_name == "fake"
