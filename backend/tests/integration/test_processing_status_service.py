"""ProcessingStatusService tests (brief §15, §16)."""

from __future__ import annotations

import uuid

import pytest
from app.core.exceptions import NotFoundError
from app.models.enums import ProcessingStatus
from app.repositories.document_version import DocumentVersionRepository
from app.services.processing_status_service import ProcessingStatusService

from tests.integration.helpers import make_document, make_version

pytestmark = pytest.mark.asyncio


async def test_marks_status_and_clears_error_on_non_failed(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    svc = ProcessingStatusService(db_session)

    await svc.mark(version.id, ProcessingStatus.PARSING)
    await svc.mark(version.id, ProcessingStatus.FAILED, error="boom")
    refreshed = await DocumentVersionRepository(db_session).get_by_id(version.id)
    assert refreshed.processing_status is ProcessingStatus.FAILED
    assert refreshed.processing_error == "boom"

    # A later non-failed transition clears the stale error.
    await svc.mark(version.id, ProcessingStatus.PARSED)
    refreshed = await DocumentVersionRepository(db_session).get_by_id(version.id)
    assert refreshed.processing_status is ProcessingStatus.PARSED
    assert refreshed.processing_error is None


async def test_mark_unknown_version_raises(db_session) -> None:
    with pytest.raises(NotFoundError):
        await ProcessingStatusService(db_session).mark(uuid.uuid4(), ProcessingStatus.PARSING)
