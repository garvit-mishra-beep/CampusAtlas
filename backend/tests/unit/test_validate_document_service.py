"""Unit tests for ValidateDocumentService — brief §3, §9, §15 ("Oversized file
rejected", "Wrong MIME rejected" examples). Pure logic, no DB/network."""

from __future__ import annotations

import io
import zipfile

import pytest
from app.core.config import get_settings
from app.core.exceptions import (
    CorruptedFileError,
    EmptyFileError,
    FileTooLargeError,
    FileTooSmallError,
    InvalidFilenameError,
    UnsupportedFileTypeError,
)
from app.services.validate_document_service import ValidateDocumentService

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture
def validator() -> ValidateDocumentService:
    get_settings.cache_clear()
    return ValidateDocumentService(get_settings())


def _pdf_bytes(size: int = 2_000) -> bytes:
    body = b"%PDF-1.4\n" + b"0" * max(0, size - 40)
    return body + b"\n%%EOF"


def _docx_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("word/document.xml", "<xml/>")
        zf.writestr("pad.txt", "x" * 1_200)
    return buf.getvalue()


# --- filename ------------------------------------------------------------------


def test_valid_pdf_filename(validator: ValidateDocumentService) -> None:
    result = validator.validate_filename("Attendance Policy.pdf")
    assert result.extension == ".pdf"
    assert result.mime_type == PDF_MIME
    assert result.sanitized.endswith(".pdf")


def test_missing_filename_rejected(validator: ValidateDocumentService) -> None:
    with pytest.raises(InvalidFilenameError):
        validator.validate_filename(None)
    with pytest.raises(InvalidFilenameError):
        validator.validate_filename("   ")


@pytest.mark.parametrize("extension", ["txt", "exe", "docm", "zip", ""])
def test_unsupported_extension_rejected(validator: ValidateDocumentService, extension: str) -> None:
    name = f"file.{extension}" if extension else "file_without_extension"
    with pytest.raises(UnsupportedFileTypeError):
        validator.validate_filename(name)


@pytest.mark.parametrize(
    "name",
    ["policy.exe.pdf", "policy.pdf.exe", "invoice.zip.docx", "notes.js.pptx"],
)
def test_double_extension_rejected(validator: ValidateDocumentService, name: str) -> None:
    with pytest.raises((InvalidFilenameError, UnsupportedFileTypeError)):
        validator.validate_filename(name)


@pytest.mark.parametrize(
    "name", ["../etc/passwd.pdf", "..\\..\\secrets.pdf", "a/b.pdf", "a\\b.pdf"]
)
def test_path_traversal_rejected(validator: ValidateDocumentService, name: str) -> None:
    with pytest.raises(InvalidFilenameError):
        validator.validate_filename(name)


def test_double_dot_without_slash_rejected(validator: ValidateDocumentService) -> None:
    with pytest.raises(InvalidFilenameError):
        validator.validate_filename("policy..pdf")


def test_filename_empty_after_control_char_stripping_rejected(
    validator: ValidateDocumentService,
) -> None:
    with pytest.raises(InvalidFilenameError):
        validator.validate_filename("\x01\x02\x03")


@pytest.mark.parametrize("stem", ["CON", "con", "PRN", "AUX", "NUL", "COM1", "lpt9"])
def test_reserved_device_name_rejected(validator: ValidateDocumentService, stem: str) -> None:
    with pytest.raises(InvalidFilenameError):
        validator.validate_filename(f"{stem}.pdf")


def test_unsafe_characters_are_sanitized_not_rejected(validator: ValidateDocumentService) -> None:
    result = validator.validate_filename("po<li>cy!@#.pdf")
    assert result.sanitized == "po_li_cy.pdf"


def test_control_characters_stripped(validator: ValidateDocumentService) -> None:
    result = validator.validate_filename("poli\x1fcy.pdf")
    assert "\x1f" not in result.sanitized


def test_null_byte_rejected(validator: ValidateDocumentService) -> None:
    with pytest.raises(InvalidFilenameError):
        validator.validate_filename("poli\x00cy.pdf")


def test_overlong_filename_rejected(validator: ValidateDocumentService) -> None:
    with pytest.raises(InvalidFilenameError):
        validator.validate_filename(("a" * 300) + ".pdf")


# --- declared mime ---------------------------------------------------------------


def test_declared_mime_mismatch_rejected(validator: ValidateDocumentService) -> None:
    with pytest.raises(UnsupportedFileTypeError):
        validator.validate_declared_mime("text/plain", ".pdf")


def test_declared_mime_match_ok(validator: ValidateDocumentService) -> None:
    validator.validate_declared_mime(PDF_MIME, ".pdf")  # does not raise


# --- size --------------------------------------------------------------------------


def test_empty_file_rejected(validator: ValidateDocumentService) -> None:
    with pytest.raises(EmptyFileError):
        validator.validate_size(0)


def test_undersized_file_rejected(validator: ValidateDocumentService) -> None:
    with pytest.raises(FileTooSmallError):
        validator.validate_size(10)


def test_oversized_file_rejected(validator: ValidateDocumentService) -> None:
    too_big = get_settings().storage.max_upload_size_bytes + 1
    with pytest.raises(FileTooLargeError):
        validator.validate_size(too_big)


def test_size_within_bounds_ok(validator: ValidateDocumentService) -> None:
    validator.validate_size(2_000)  # does not raise


# --- content sniffing --------------------------------------------------------------


def test_content_matches_extension_ok(validator: ValidateDocumentService) -> None:
    validator.validate_content(_pdf_bytes()[:65_536], ".pdf")  # does not raise


def test_content_mismatch_rejected(validator: ValidateDocumentService) -> None:
    """An EXE renamed to .pdf must be caught by magic bytes, not the
    extension (brief §3: "Never trust only the extension.")."""
    exe_header = b"MZ" + b"\x00" * 200
    with pytest.raises(UnsupportedFileTypeError):
        validator.validate_content(exe_header, ".pdf")


def test_docx_content_recognized(validator: ValidateDocumentService) -> None:
    validator.validate_content(_docx_bytes(), ".docx")  # does not raise


# --- structural corruption ----------------------------------------------------------


def test_truncated_pdf_missing_eof_rejected(validator: ValidateDocumentService) -> None:
    truncated = io.BytesIO(b"%PDF-1.4\n" + b"0" * 2000)  # no %%EOF
    with pytest.raises(CorruptedFileError):
        validator.validate_structure(truncated, ".pdf")


def test_well_formed_pdf_structure_ok(validator: ValidateDocumentService) -> None:
    validator.validate_structure(io.BytesIO(_pdf_bytes()), ".pdf")  # does not raise


def test_corrupted_zip_rejected(validator: ValidateDocumentService) -> None:
    garbage = io.BytesIO(b"PK\x03\x04" + b"not a real zip" * 50)
    with pytest.raises(CorruptedFileError):
        validator.validate_structure(garbage, ".docx")


def test_well_formed_docx_structure_ok(validator: ValidateDocumentService) -> None:
    validator.validate_structure(io.BytesIO(_docx_bytes()), ".docx")  # does not raise
