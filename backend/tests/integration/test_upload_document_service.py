"""UploadDocumentService tests — brief §15: transaction rollback, duplicate
checksum, service-level upload/delete behavior. Runs against the in-memory
SQLite `db_session` fixture and the fake storage/queue backends (no live
MinIO/Redis needed)."""

from __future__ import annotations

import io
import uuid
import zipfile
from datetime import UTC, datetime

import pytest
from app.core.config import get_settings
from app.core.exceptions import ConflictError, DuplicateDocumentError, NotFoundError
from app.models.enums import LifecycleStatus, ProcessingStatus, SourceType
from app.repositories.document_version import DocumentVersionRepository
from app.services.create_upload_job_service import JobQueueError
from app.services.inputs import ExistingDocumentUploadInput, NewDocumentUploadInput
from app.services.upload_document_service import UploadDocumentService
from app.services.version_service import VersionService
from fastapi import UploadFile
from starlette.datastructures import Headers

from tests.conftest import FakeArqPool, FakeMinioClient
from tests.integration.helpers import make_document

pytestmark = pytest.mark.asyncio

PDF_MIME = "application/pdf"
BUCKET = "campusatlas-documents"


def _pdf_upload_file(*, filename: str = "policy.pdf", unique: str = "") -> UploadFile:
    body = b"%PDF-1.4\n" + unique.encode() + b"\n" + b"0" * 1200 + b"\n%%EOF"
    return UploadFile(
        file=io.BytesIO(body),
        filename=filename,
        headers=Headers({"content-type": PDF_MIME}),
    )


def _docx_upload_file(*, filename: str = "policy.docx", unique: str = "") -> UploadFile:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("word/document.xml", f"<xml>{unique}</xml>")
        zf.writestr("pad.txt", "x" * 1_200)
    return UploadFile(
        file=io.BytesIO(buf.getvalue()),
        filename=filename,
        headers=Headers(
            {
                "content-type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            }
        ),
    )


def _new_document_input(**overrides) -> NewDocumentUploadInput:
    base = {
        "title": "Attendance Policy",
        "source_type": SourceType.POLICY,
        "priority_tier": 2,
        "institution_id": uuid.uuid4(),
        "language": "en",
        "effective_date": datetime(2026, 1, 1, tzinfo=UTC),
    }
    base.update(overrides)
    return NewDocumentUploadInput(**base)


def _service(session, storage: FakeMinioClient, arq: FakeArqPool) -> UploadDocumentService:
    get_settings.cache_clear()
    return UploadDocumentService(
        session, storage_client=storage, arq_pool=arq, settings=get_settings()
    )


async def test_upload_new_document_creates_draft_and_queues(
    db_session, admin_user, fake_storage, fake_arq
) -> None:
    service = _service(db_session, fake_storage, fake_arq)
    version = await service.upload_new_document(
        actor_id=admin_user.id, file=_pdf_upload_file(unique="a"), data=_new_document_input()
    )

    assert version.lifecycle_status is LifecycleStatus.DRAFT
    assert version.version_number == 1
    assert version.processing_status is ProcessingStatus.QUEUED
    assert (BUCKET, version.file_path) in fake_storage.objects
    assert fake_arq.enqueued == [
        {
            "function": "ingest_document",
            "document_version_id": str(version.id),
            "storage_path": version.file_path,
        }
    ]


async def test_upload_new_version_increments_version_number(
    db_session, admin_user, fake_storage, fake_arq
) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    service = _service(db_session, fake_storage, fake_arq)

    v1 = await service.upload_new_version(
        actor_id=admin_user.id,
        document_id=doc.id,
        file=_pdf_upload_file(unique="v1"),
        data=ExistingDocumentUploadInput(effective_date=datetime(2026, 1, 1, tzinfo=UTC)),
    )
    v2 = await service.upload_new_version(
        actor_id=admin_user.id,
        document_id=doc.id,
        file=_pdf_upload_file(unique="v2"),
        data=ExistingDocumentUploadInput(effective_date=datetime(2026, 1, 1, tzinfo=UTC)),
    )

    assert v1.version_number == 1
    assert v2.version_number == 2


async def test_upload_new_version_missing_document_404(
    db_session, admin_user, fake_storage, fake_arq
) -> None:
    service = _service(db_session, fake_storage, fake_arq)
    with pytest.raises(NotFoundError):
        await service.upload_new_version(
            actor_id=admin_user.id,
            document_id=uuid.uuid4(),
            file=_pdf_upload_file(),
            data=ExistingDocumentUploadInput(effective_date=datetime(2026, 1, 1, tzinfo=UTC)),
        )


async def test_docx_upload_accepted(db_session, admin_user, fake_storage, fake_arq) -> None:
    service = _service(db_session, fake_storage, fake_arq)
    version = await service.upload_new_document(
        actor_id=admin_user.id,
        file=_docx_upload_file(unique="a"),
        data=_new_document_input(),
    )
    assert (
        version.mime_type
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


# --- duplicate checksum ------------------------------------------------------------


async def test_duplicate_checksum_rejected_without_double_storage(
    db_session, admin_user, fake_storage, fake_arq
) -> None:
    service = _service(db_session, fake_storage, fake_arq)
    first = await service.upload_new_document(
        actor_id=admin_user.id, file=_pdf_upload_file(unique="same"), data=_new_document_input()
    )
    assert len(fake_storage.objects) == 1

    with pytest.raises(DuplicateDocumentError) as exc_info:
        await service.upload_new_document(
            actor_id=admin_user.id,
            file=_pdf_upload_file(unique="same"),
            data=_new_document_input(title="Different Title"),
        )

    assert exc_info.value.existing_version_id == str(first.id)
    # No second object was ever written to storage.
    assert len(fake_storage.objects) == 1


# --- transaction rollback ------------------------------------------------------------


async def test_storage_failure_creates_no_database_rows(
    db_session, admin_user, fake_storage, fake_arq
) -> None:
    fake_storage.fail_put = True
    service = _service(db_session, fake_storage, fake_arq)

    with pytest.raises(OSError):
        await service.upload_new_document(
            actor_id=admin_user.id, file=_pdf_upload_file(unique="x"), data=_new_document_input()
        )

    await db_session.rollback()
    page = await DocumentVersionRepository(db_session).list_uploads_page()
    assert page.items == []


async def test_upload_new_version_storage_failure_creates_no_new_row(
    db_session, admin_user, fake_storage, fake_arq
) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    service = _service(db_session, fake_storage, fake_arq)

    fake_storage.fail_put = True
    with pytest.raises(OSError):
        await service.upload_new_version(
            actor_id=admin_user.id,
            document_id=doc.id,
            file=_pdf_upload_file(unique="fails"),
            data=ExistingDocumentUploadInput(effective_date=datetime(2026, 1, 1, tzinfo=UTC)),
        )

    await db_session.rollback()
    versions = await DocumentVersionRepository(db_session).list_by_document(doc.id)
    assert versions == []


async def test_upload_new_version_queue_failure_removes_object_and_rolls_back(
    db_session, admin_user, fake_storage, fake_arq
) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    service = _service(db_session, fake_storage, fake_arq)

    fake_arq.fail_enqueue = True
    with pytest.raises(JobQueueError):
        await service.upload_new_version(
            actor_id=admin_user.id,
            document_id=doc.id,
            file=_pdf_upload_file(unique="fails-queue"),
            data=ExistingDocumentUploadInput(effective_date=datetime(2026, 1, 1, tzinfo=UTC)),
        )

    assert fake_storage.objects == {}
    await db_session.rollback()
    versions = await DocumentVersionRepository(db_session).list_by_document(doc.id)
    assert versions == []


async def test_queue_failure_removes_stored_object_and_db_rolls_back(
    db_session, admin_user, fake_storage, fake_arq
) -> None:
    fake_arq.fail_enqueue = True
    service = _service(db_session, fake_storage, fake_arq)

    with pytest.raises(JobQueueError):
        await service.upload_new_document(
            actor_id=admin_user.id, file=_pdf_upload_file(unique="y"), data=_new_document_input()
        )

    # Compensating action already ran inside the service.
    assert fake_storage.objects == {}

    await db_session.rollback()
    page = await DocumentVersionRepository(db_session).list_uploads_page()
    assert page.items == []


# --- delete ------------------------------------------------------------------------


async def test_delete_draft_upload_removes_row_and_object(
    db_session, admin_user, fake_storage, fake_arq
) -> None:
    service = _service(db_session, fake_storage, fake_arq)
    version = await service.upload_new_document(
        actor_id=admin_user.id, file=_pdf_upload_file(unique="z"), data=_new_document_input()
    )
    object_key = version.file_path
    assert (BUCKET, object_key) in fake_storage.objects

    await service.delete_upload(
        document_id=version.document_id, version_id=version.id, actor_id=admin_user.id
    )

    assert (BUCKET, object_key) not in fake_storage.objects
    assert await DocumentVersionRepository(db_session).get_by_id(version.id) is None


async def test_delete_non_draft_upload_rejected(
    db_session, admin_user, fake_storage, fake_arq
) -> None:
    service = _service(db_session, fake_storage, fake_arq)
    version = await service.upload_new_document(
        actor_id=admin_user.id, file=_pdf_upload_file(unique="w"), data=_new_document_input()
    )
    await VersionService(db_session).publish_version(
        actor_id=admin_user.id, document_id=version.document_id, version_id=version.id
    )

    with pytest.raises(ConflictError):
        await service.delete_upload(
            document_id=version.document_id, version_id=version.id, actor_id=admin_user.id
        )


async def test_delete_missing_upload_404(db_session, admin_user, fake_storage, fake_arq) -> None:
    service = _service(db_session, fake_storage, fake_arq)
    with pytest.raises(NotFoundError):
        await service.delete_upload(
            document_id=uuid.uuid4(), version_id=uuid.uuid4(), actor_id=admin_user.id
        )
