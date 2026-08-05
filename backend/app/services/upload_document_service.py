"""Upload orchestration — the workflow from brief §6:

    Validation -> SHA256 -> MinIO Storage -> Database -> Job Creation -> Response

No parsing happens here or anywhere in this phase (brief, Constraints). This
service only validates, hashes, stores, persists governance metadata, and
enqueues an ingestion job for a *later* phase to pick up.

Transaction rules (brief §8):
  * A rejected validation never touches storage or the database.
  * If storage fails, no database row exists yet (storage happens first) —
    nothing to roll back.
  * If the database or the job queue fails *after* storage succeeded, the
    stored object is explicitly removed before the exception propagates; the
    request's own session rollback (app.db.session.get_session) undoes the
    database side. Neither side is ever left orphaned.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime

from arq.connections import ArqRedis
from fastapi import UploadFile
from minio import Minio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppError, ConflictError, DuplicateDocumentError, NotFoundError
from app.core.logging import get_logger
from app.iam.principal import Principal
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.enums import AuditAction, AuditTargetType, LifecycleStatus, ProcessingStatus, UserRole
from app.repositories.audit import AuditRepository
from app.repositories.document import DocumentRepository
from app.repositories.document_version import DocumentVersionRepository
from app.services.create_upload_job_service import CreateUploadJobService
from app.services.inputs import ExistingDocumentUploadInput, NewDocumentUploadInput
from app.services.store_document_service import StoreDocumentService
from app.services.validate_document_service import (
    SNIFF_HEADER_BYTES,
    ValidatedFilename,
    ValidateDocumentService,
)

_logger = get_logger(__name__)


class UploadDocumentService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        storage_client: Minio,
        arq_pool: ArqRedis,
        settings: Settings,
    ) -> None:
        self._session = session
        self._documents = DocumentRepository(session)
        self._versions = DocumentVersionRepository(session)
        self._audit = AuditRepository(session)
        self._validator = ValidateDocumentService(settings)
        self._store = StoreDocumentService(session, storage_client, settings.storage.bucket)
        self._jobs = CreateUploadJobService(arq_pool)

    # --- public API ------------------------------------------------------------

    async def upload_new_document(
        self,
        *,
        principal: Principal | None = None,
        actor_id: uuid.UUID | None = None,
        file: UploadFile,
        data: NewDocumentUploadInput,
    ) -> DocumentVersion:
        """Creates a brand-new Document plus its first draft DocumentVersion."""
        import time
        from app.iam.metrics import (
            record_upload_success,
            record_upload_failed,
            record_upload_rejected,
        )
        from app.services.academic import AcademicHierarchyService
        from app.repositories.academic import TeacherAssignmentRepository

        if principal is None:
            if actor_id is None:
                raise ValueError("Either principal or actor_id must be provided.")
            from app.iam.auth_provider import get_auth_provider

            principal = await get_auth_provider().authenticate(self._session, actor_id=str(actor_id))

        start_time = time.perf_counter()
        actor_id = principal.user_id
        actor_role = next(iter(principal.roles), UserRole.STUDENT)

        _logger.info("upload started", extra={"upload_filename": file.filename})

        # 1. Run Hierarchy Validations (reject inactive, mismatched, deleted)
        if data.department_id is not None or data.semester_id is not None or data.subject_id is not None:
            if data.department_id is None or data.semester_id is None or data.subject_id is None:
                raise AppError(
                    "All hierarchy levels (department_id, semester_id, subject_id) must be specified if any are present.",
                    status_code=400,
                )
            try:
                hierarchy = AcademicHierarchyService(self._session)
                await hierarchy.validate_hierarchy(
                    institution_id=data.institution_id,
                    department_id=data.department_id,
                    semester_id=data.semester_id,
                    subject_id=data.subject_id,
                )
            except Exception as exc:
                record_upload_rejected(
                    uploader_id=actor_id,
                    reason="hierarchy_validation_failure",
                    details={
                        "institution_id": data.institution_id,
                        "department_id": data.department_id,
                        "semester_id": data.semester_id,
                        "subject_id": data.subject_id,
                        "error": str(exc),
                    },
                )
                await self._audit.record(
                    actor_id=actor_id,
                    action=AuditAction.VALIDATION_FAILED,
                    target_id=data.subject_id,
                    target_type=AuditTargetType.DOCUMENT,
                    metadata={
                        "reason": "hierarchy_validation_failure",
                        "error": str(exc),
                        "institution_id": str(data.institution_id),
                        "department_id": str(data.department_id),
                        "semester_id": str(data.semester_id),
                        "subject_id": str(data.subject_id),
                    },
                )
                await self._session.commit()
                raise

        # 2. If it's a teacher, resolve teacher assignment and verify assignment is active/valid.
        teacher_assignment_id = None
        if principal.is_teacher and not principal.is_admin:
            if data.subject_id is None:
                from app.core.exceptions import ForbiddenError

                raise ForbiddenError("Subject ID must be provided for teacher uploads.")
            assign_repo = TeacherAssignmentRepository(self._session)
            assignment = await assign_repo.get_active_by_teacher_and_subject(
                teacher_id=actor_id, subject_id=data.subject_id
            )
            if not assignment:
                record_upload_rejected(
                    uploader_id=actor_id,
                    reason="assignment_validation_failure",
                    details={
                        "teacher_id": actor_id,
                        "subject_id": data.subject_id,
                    },
                )
                await self._audit.record(
                    actor_id=actor_id,
                    action=AuditAction.VALIDATION_FAILED,
                    target_id=data.subject_id,
                    target_type=AuditTargetType.DOCUMENT,
                    metadata={
                        "reason": "assignment_validation_failure",
                        "teacher_id": str(actor_id),
                        "subject_id": str(data.subject_id),
                    },
                )
                await self._session.commit()
                from app.core.exceptions import ForbiddenError

                raise ForbiddenError("Teacher does not have an active assignment to this subject.")
            teacher_assignment_id = assignment.id

        # 3. File validation pipeline (checksum, sniff extension, check size)
        try:
            validated, checksum, size = await self._run_validation_pipeline(file)
        except Exception as exc:
            record_upload_failed(uploader_id=actor_id, reason=str(exc))
            await self._audit.record(
                actor_id=actor_id,
                action=AuditAction.UPLOAD_REJECTED,
                target_id=uuid.UUID("00000000-0000-0000-0000-000000000000"),
                target_type=AuditTargetType.DOCUMENT,
                metadata={
                    "reason": "file_validation_failure",
                    "error": str(exc),
                    "filename": file.filename,
                },
            )
            await self._session.commit()
            raise

        document_id = uuid.uuid4()
        version_id = uuid.uuid4()
        object_name = self._object_name(document_id, version_id, validated.extension)

        _logger.info(
            "storage upload starting",
            extra={"document_id": str(document_id), "checksum": checksum},
        )
        await self._store.store(
            object_name=object_name, file=file, size=size, content_type=validated.mime_type
        )
        _logger.info("storage completed", extra={"document_id": str(document_id)})

        try:
            document = Document(
                id=document_id,
                title=data.title,
                source_type=data.source_type,
                priority_tier=data.priority_tier,
                institution_id=data.institution_id,
                department_id=data.department_id,
                semester_id=data.semester_id,
                subject_id=data.subject_id,
                uploaded_by=actor_id,
                uploaded_by_role=actor_role.value,
                teacher_assignment_id=teacher_assignment_id,
                created_by=actor_id,
                updated_by=None,
                ownership_timestamp=datetime.utcnow(),
                department=data.department,
                language=data.language,
            )
            await self._documents.add(document)
            await self._audit.record(
                actor_id=actor_id,
                action=AuditAction.DOCUMENT_CREATED,
                target_id=document.id,
                target_type=AuditTargetType.DOCUMENT,
                metadata={
                    "title": data.title,
                    "source_type": data.source_type.value,
                    "institution_id": str(data.institution_id),
                    "department_id": str(data.department_id) if data.department_id else None,
                    "semester_id": str(data.semester_id) if data.semester_id else None,
                    "subject_id": str(data.subject_id) if data.subject_id else None,
                    "uploaded_by": str(actor_id),
                    "uploaded_by_role": actor_role.value,
                },
            )

            version = self._build_version(
                document_id=document.id,
                version_id=version_id,
                version_number=1,
                effective_date=data.effective_date,
                object_name=object_name,
                validated=validated,
                checksum=checksum,
                size=size,
                actor_id=actor_id,
            )
            await self._persist_and_enqueue(
                actor_id=actor_id, version=version, object_name=object_name
            )

            latency_ms = (time.perf_counter() - start_time) * 1000.0
            record_upload_success(
                document_id=document_id,
                version_id=version_id,
                uploader_id=actor_id,
                subject_id=data.subject_id or uuid.UUID("00000000-0000-0000-0000-000000000000"),
                latency_ms=latency_ms,
            )
        except Exception as exc:
            await self._store.remove(object_name)
            _logger.warning(
                "upload failed after storage; object removed",
                extra={"document_id": str(document_id)},
            )
            record_upload_failed(uploader_id=actor_id, reason=str(exc))
            raise

        return version

    async def upload_new_version(
        self,
        *,
        principal: Principal | None = None,
        actor_id: uuid.UUID | None = None,
        document_id: uuid.UUID,
        file: UploadFile,
        data: ExistingDocumentUploadInput,
    ) -> DocumentVersion:
        """Adds a new draft DocumentVersion to an already-existing Document."""
        import time
        from app.iam.metrics import (
            record_upload_success,
            record_upload_failed,
            record_upload_rejected,
        )
        from app.services.academic import AcademicHierarchyService

        if principal is None:
            if actor_id is None:
                raise ValueError("Either principal or actor_id must be provided.")
            from app.iam.auth_provider import get_auth_provider

            principal = await get_auth_provider().authenticate(self._session, actor_id=str(actor_id))

        start_time = time.perf_counter()
        actor_id = principal.user_id

        document = await self._documents.get_by_id(document_id)
        if document is None:
            raise NotFoundError(f"Document {document_id} not found.")

        # 1. Run Hierarchy Validations (reject inactive, mismatched, deleted)
        if document.department_id is not None or document.semester_id is not None or document.subject_id is not None:
            try:
                hierarchy = AcademicHierarchyService(self._session)
                await hierarchy.validate_hierarchy(
                    institution_id=document.institution_id,
                    department_id=document.department_id,
                    semester_id=document.semester_id,
                    subject_id=document.subject_id,
                )
            except Exception as exc:
                record_upload_rejected(
                    uploader_id=actor_id,
                    reason="hierarchy_validation_failure",
                    details={
                        "institution_id": document.institution_id,
                        "department_id": document.department_id,
                        "semester_id": document.semester_id,
                        "subject_id": document.subject_id,
                        "error": str(exc),
                    },
                )
                await self._audit.record(
                    actor_id=actor_id,
                    action=AuditAction.VALIDATION_FAILED,
                    target_id=document.subject_id,
                    target_type=AuditTargetType.DOCUMENT,
                    metadata={
                        "reason": "hierarchy_validation_failure",
                        "error": str(exc),
                        "institution_id": str(document.institution_id),
                        "department_id": str(document.department_id),
                        "semester_id": str(document.semester_id),
                        "subject_id": str(document.subject_id),
                    },
                )
                await self._session.commit()
                raise

        _logger.info(
            "upload started",
            extra={"document_id": str(document_id), "upload_filename": file.filename},
        )
        try:
            validated, checksum, size = await self._run_validation_pipeline(file)
        except Exception as exc:
            record_upload_failed(uploader_id=actor_id, reason=str(exc))
            await self._audit.record(
                actor_id=actor_id,
                action=AuditAction.UPLOAD_REJECTED,
                target_id=document_id,
                target_type=AuditTargetType.DOCUMENT,
                metadata={
                    "reason": "file_validation_failure",
                    "error": str(exc),
                    "filename": file.filename,
                },
            )
            await self._session.commit()
            raise

        version_id = uuid.uuid4()
        object_name = self._object_name(document_id, version_id, validated.extension)
        next_number = await self._versions.get_max_version_number(document_id) + 1

        _logger.info(
            "storage upload starting",
            extra={"document_id": str(document_id), "checksum": checksum},
        )
        await self._store.store(
            object_name=object_name, file=file, size=size, content_type=validated.mime_type
        )
        _logger.info("storage completed", extra={"document_id": str(document_id)})

        try:
            # New document versions inherit uploader (uploaded_by) from document
            version = self._build_version(
                document_id=document_id,
                version_id=version_id,
                version_number=next_number,
                effective_date=data.effective_date,
                object_name=object_name,
                validated=validated,
                checksum=checksum,
                size=size,
                actor_id=document.uploaded_by,
            )
            await self._persist_and_enqueue(
                actor_id=actor_id, version=version, object_name=object_name
            )

            latency_ms = (time.perf_counter() - start_time) * 1000.0
            record_upload_success(
                document_id=document_id,
                version_id=version_id,
                uploader_id=actor_id,
                subject_id=document.subject_id or uuid.UUID("00000000-0000-0000-0000-000000000000"),
                latency_ms=latency_ms,
            )
        except Exception as exc:
            await self._store.remove(object_name)
            _logger.warning(
                "upload failed after storage; object removed",
                extra={"document_id": str(document_id)},
            )
            record_upload_failed(uploader_id=actor_id, reason=str(exc))
            raise

        return version

    async def delete_upload(
        self, *, document_id: uuid.UUID, version_id: uuid.UUID, actor_id: uuid.UUID
    ) -> None:
        """Deletes a draft (never-published) upload — both the DB row and the
        stored object. Governance-safe: refuses anything that ever became
        `active` (docs/04 §3.1's forward-only lifecycle has no delete)."""

        version = await self._versions.get_by_id(version_id)
        if version is None or version.document_id != document_id:
            raise NotFoundError(f"Upload {version_id} not found for document {document_id}.")
        if version.lifecycle_status is not LifecycleStatus.DRAFT:
            raise ConflictError("Only a draft upload can be deleted.")

        object_name = version.file_path
        await self._audit.record(
            actor_id=actor_id,
            action=AuditAction.VERSION_DELETED,
            target_id=version.id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={"document_id": str(document_id)},
        )
        await self._versions.delete(version)
        await self._store.remove(object_name)

        from app.iam.metrics import record_delete_operation

        record_delete_operation(document_id, version_id, actor_id)

    # --- internals ---------------------------------------------------------------

    async def _run_validation_pipeline(
        self, file: UploadFile
    ) -> tuple[ValidatedFilename, str, int]:
        validated = self._validator.validate_filename(file.filename)
        self._validator.validate_declared_mime(file.content_type, validated.extension)

        # Size (including empty-file detection) is checked before content
        # sniffing: an empty/near-empty file has no usable magic bytes, and
        # brief §3 treats "empty file" as its own distinct failure mode, not
        # a generic "unsupported type".
        checksum, size = await self._store.hash_and_measure(file)
        self._validator.validate_size(size)

        header = await file.read(SNIFF_HEADER_BYTES)
        await file.seek(0)
        self._validator.validate_content(header, validated.extension)

        await asyncio.to_thread(self._validator.validate_structure, file.file, validated.extension)
        await file.seek(0)

        duplicate = await self._store.find_duplicate(checksum)
        if duplicate is not None:
            raise DuplicateDocumentError(
                f"An identical file already exists as version {duplicate.id}.",
                existing_version_id=str(duplicate.id),
            )

        return validated, checksum, size

    @staticmethod
    def _object_name(document_id: uuid.UUID, version_id: uuid.UUID, extension: str) -> str:
        return f"documents/{document_id}/{version_id}{extension}"

    @staticmethod
    def _build_version(
        *,
        document_id: uuid.UUID,
        version_id: uuid.UUID,
        version_number: int,
        effective_date: datetime,
        object_name: str,
        validated: ValidatedFilename,
        checksum: str,
        size: int,
        actor_id: uuid.UUID,
    ) -> DocumentVersion:
        return DocumentVersion(
            id=version_id,
            document_id=document_id,
            version_number=version_number,
            lifecycle_status=LifecycleStatus.DRAFT,
            effective_date=effective_date,
            file_path=object_name,
            original_filename=validated.sanitized,
            mime_type=validated.mime_type,
            checksum=checksum,
            file_size=size,
            processing_status=ProcessingStatus.UPLOADED,
            uploaded_by=actor_id,
        )

    async def _persist_and_enqueue(
        self, *, actor_id: uuid.UUID, version: DocumentVersion, object_name: str
    ) -> None:
        await self._versions.add(version)
        await self._audit.record(
            actor_id=actor_id,
            action=AuditAction.VERSION_CREATED,
            target_id=version.id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={
                "document_id": str(version.document_id),
                "version_number": version.version_number,
                "checksum": version.checksum,
            },
        )
        _logger.info("database committed", extra={"document_version_id": str(version.id)})

        await self._jobs.enqueue(document_version_id=version.id, storage_path=object_name)
        version.processing_status = ProcessingStatus.QUEUED
        await self._versions.flush()
        _logger.info("queue created", extra={"document_version_id": str(version.id)})
