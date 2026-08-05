"""Request-schema validation tests (pure, no DB) — brief §11 / Phase 3A §11.

File-content validation (extension/MIME/magic-bytes/size/filename safety) is
schema-independent (it needs actual bytes) and is tested separately in
tests/unit/test_validate_document_service.py.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from app.api.v1.schemas import (
    DocumentCreateRequest,
    ExistingDocumentUploadForm,
    NewDocumentUploadForm,
)
from app.models.enums import SourceType
from pydantic import ValidationError


def _doc(**overrides):
    base = {
        "title": "Attendance Policy",
        "source_type": SourceType.POLICY,
        "priority_tier": 2,
        "institution_id": uuid.uuid4(),
        "language": "en",
    }
    base.update(overrides)
    return base


def _upload_form(**overrides):
    base = {
        "title": "Attendance Policy",
        "source_type": SourceType.POLICY,
        "priority_tier": 2,
        "institution_id": uuid.uuid4(),
        "language": "en",
        "effective_date": datetime(2026, 1, 1, tzinfo=UTC),
    }
    base.update(overrides)
    return base


def test_valid_document_request() -> None:
    req = DocumentCreateRequest(**_doc())
    assert req.title == "Attendance Policy"


def test_title_is_stripped_and_rejected_when_blank() -> None:
    assert DocumentCreateRequest(**_doc(title="  Hello  ")).title == "Hello"
    with pytest.raises(ValidationError):
        DocumentCreateRequest(**_doc(title="   "))


@pytest.mark.parametrize("tier", [0, 6, -1, 100])
def test_priority_tier_range(tier: int) -> None:
    with pytest.raises(ValidationError):
        DocumentCreateRequest(**_doc(priority_tier=tier))


@pytest.mark.parametrize("lang", ["eng", "E", "12", "En"])
def test_language_must_be_iso_639_1(lang: str) -> None:
    with pytest.raises(ValidationError):
        DocumentCreateRequest(**_doc(language=lang))


def test_unknown_field_rejected() -> None:
    with pytest.raises(ValidationError):
        DocumentCreateRequest(**_doc(student_id=uuid.uuid4()))  # scope-leak guard


def test_valid_new_document_upload_form() -> None:
    form = NewDocumentUploadForm(**_upload_form())
    assert form.title == "Attendance Policy"


def test_new_document_upload_form_requires_effective_date() -> None:
    payload = _upload_form()
    del payload["effective_date"]
    with pytest.raises(ValidationError):
        NewDocumentUploadForm(**payload)


def test_new_document_upload_form_rejects_unknown_field() -> None:
    with pytest.raises(ValidationError):
        NewDocumentUploadForm(**_upload_form(student_id=uuid.uuid4()))


def test_existing_document_upload_form_requires_effective_date() -> None:
    with pytest.raises(ValidationError):
        ExistingDocumentUploadForm()
    assert ExistingDocumentUploadForm(
        effective_date=datetime(2026, 1, 1, tzinfo=UTC)
    ).effective_date == datetime(2026, 1, 1, tzinfo=UTC)
