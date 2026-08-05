"""File validation — the gate every upload passes through before anything is
hashed, stored, or persisted (Phase 3A brief §2, §3, §9).

Pure(ish) validation logic: string/byte inspection only, no network or
database I/O, no storage writes. Structural checks (`validate_structure`) read
from the already-buffered upload stream but perform no I/O of their own beyond
that. Never trusts the client-declared filename or Content-Type alone — every
signal (extension, declared MIME, sniffed magic bytes) must agree.
"""

from __future__ import annotations

import re
import unicodedata
import zipfile
from dataclasses import dataclass
from typing import IO

import filetype

from app.core.config import Settings
from app.core.exceptions import (
    CorruptedFileError,
    EmptyFileError,
    FileTooLargeError,
    FileTooSmallError,
    InvalidFilenameError,
    UnsupportedFileTypeError,
)

# PDF / DOCX / PPTX only (PRD §11 Knowledge Base Management). The single
# source of truth for supported extensions/MIME types — app.api.v1.schemas
# imports from here, not the other way around (Clean Architecture: API
# depends on services, not vice versa).
SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}
ALLOWED_MIME_TYPES: frozenset[str] = frozenset(SUPPORTED_EXTENSIONS.values())

# Extensions that must never appear anywhere in an uploaded filename —
# executables, scripts, and archives (brief §3: "Reject executable files.
# Reject archives."), used both as a direct final-extension check and to catch
# double extensions (e.g. "policy.pdf.exe").
_DANGEROUS_EXTENSIONS: frozenset[str] = frozenset(
    {
        "exe",
        "bat",
        "cmd",
        "com",
        "scr",
        "msi",
        "msix",
        "ps1",
        "psm1",
        "vbs",
        "vbe",
        "js",
        "jse",
        "wsf",
        "wsh",
        "sh",
        "bash",
        "app",
        "jar",
        "apk",
        "dll",
        "so",
        "zip",
        "rar",
        "7z",
        "tar",
        "gz",
        "bz2",
        "iso",
        "img",
        "html",
        "htm",
        "php",
        "asp",
        "aspx",
        "jsp",
    }
)

# Windows reserved device names (case-insensitive), with or without an
# extension — a filename stem matching one of these is unsafe on a Windows
# filesystem/backup target even though the object itself is stored under a
# UUID key (defense in depth for the display name).
_RESERVED_STEMS: frozenset[str] = frozenset(
    {"con", "prn", "aux", "nul"}
    | {f"com{i}" for i in range(1, 10)}
    | {f"lpt{i}" for i in range(1, 10)}
)

# After sanitization, only these characters may remain in the filename stem:
# unicode word characters (letters/digits/underscore, any script — PRD's
# BGE-M3 multilingual scope means titles may be non-Latin), space, dot,
# hyphen, and parentheses.
_SAFE_CHAR_PATTERN = re.compile(r"[^\w \-.()]", re.UNICODE)

_MAX_FILENAME_LENGTH = 255
# How much of the file's head to read for magic-byte sniffing — large enough
# for filetype's OOXML matcher, which scans up to ~4 zip entries within the
# first ~24KB of a DOCX/PPTX.
SNIFF_HEADER_BYTES = 65_536


@dataclass(frozen=True, slots=True)
class ValidatedFilename:
    sanitized: str
    extension: str  # lowercase, includes leading dot, e.g. ".pdf"
    mime_type: str  # canonical MIME for `extension`


class ValidateDocumentService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    # --- filename ------------------------------------------------------------

    def validate_filename(self, raw_filename: str | None) -> ValidatedFilename:
        if not raw_filename or not raw_filename.strip():
            raise InvalidFilenameError("Filename is required.")

        # Path traversal: only the basename may ever be treated as the
        # filename. Reject outright rather than silently stripping directories
        # — a client sending a path is either broken or hostile, and object
        # storage never uses this value as a path anyway (UUID keys).
        normalized = unicodedata.normalize("NFKC", raw_filename)
        if "/" in normalized or "\\" in normalized or "\x00" in normalized:
            raise InvalidFilenameError("Filename must not contain path separators.")
        if ".." in normalized:
            raise InvalidFilenameError("Filename must not contain '..'.")
        # Strip control characters (Phase 3A brief §9: "unexpected Unicode").
        normalized = "".join(ch for ch in normalized if unicodedata.category(ch) != "Cc")
        normalized = normalized.strip()
        if not normalized:
            raise InvalidFilenameError("Filename is empty after sanitization.")
        if len(normalized) > _MAX_FILENAME_LENGTH:
            raise InvalidFilenameError(f"Filename exceeds {_MAX_FILENAME_LENGTH} characters.")

        stem, sep, ext_part = normalized.rpartition(".")
        if not sep:  # no dot at all
            raise UnsupportedFileTypeError(
                f"File must have one of these extensions: {sorted(SUPPORTED_EXTENSIONS)}"
            )
        extension = f".{ext_part.lower()}"
        if extension not in SUPPORTED_EXTENSIONS:
            raise UnsupportedFileTypeError(
                f"Unsupported file extension '{extension}'; "
                f"allowed: {sorted(SUPPORTED_EXTENSIONS)}"
            )

        # Double extension (brief §9): any earlier dot-segment in the stem
        # matching a dangerous extension is a red flag ("policy.pdf.exe" has
        # already failed above since .exe isn't allowed as the *final*
        # extension — this catches "policy.exe.pdf", where .pdf *is* the
        # final extension but the payload is disguised).
        segments = stem.split(".")
        if any(seg.lower() in _DANGEROUS_EXTENSIONS for seg in segments[1:]):
            raise InvalidFilenameError("Filename contains a disallowed double extension.")

        # Reserved device name (the part before the first dot, case-insensitive).
        first_segment = segments[0].strip().lower()
        if first_segment in _RESERVED_STEMS:
            raise InvalidFilenameError(f"'{segments[0]}' is a reserved filename.")

        sanitized_stem = _SAFE_CHAR_PATTERN.sub("_", stem).strip(" ._") or "document"
        sanitized = f"{sanitized_stem}{extension}"
        return ValidatedFilename(
            sanitized=sanitized, extension=extension, mime_type=SUPPORTED_EXTENSIONS[extension]
        )

    # --- declared metadata -----------------------------------------------------

    def validate_declared_mime(self, content_type: str | None, extension: str) -> None:
        """The client-declared Content-Type must match what the extension
        implies. Never trusted alone (brief §3) — always cross-checked against
        sniffed content in `validate_content`."""

        expected = SUPPORTED_EXTENSIONS[extension]
        if content_type != expected:
            raise UnsupportedFileTypeError(
                f"Declared content type '{content_type}' does not match extension "
                f"'{extension}' (expected '{expected}')."
            )

    def validate_size(self, size: int) -> None:
        if size == 0:
            raise EmptyFileError("Uploaded file is empty.")
        if size < self._settings.storage.min_upload_size_bytes:
            raise FileTooSmallError(
                f"File is smaller than the minimum allowed size "
                f"({self._settings.storage.min_upload_size_bytes} bytes)."
            )
        if size > self._settings.storage.max_upload_size_bytes:
            raise FileTooLargeError(
                f"File exceeds the maximum allowed size "
                f"({self._settings.storage.max_upload_size_bytes} bytes)."
            )

    # --- content ---------------------------------------------------------------

    def validate_content(self, header: bytes, extension: str) -> None:
        """Cross-checks the file's real magic-byte type against the extension
        — the load-bearing check (brief §3: "Never trust only the
        extension.")."""

        kind = filetype.guess(header)
        expected_mime = SUPPORTED_EXTENSIONS[extension]
        if kind is None or kind.mime != expected_mime:
            sniffed = kind.mime if kind is not None else "unknown"
            raise UnsupportedFileTypeError(
                f"File content does not match its extension '{extension}' "
                f"(sniffed type: {sniffed})."
            )

    def validate_structure(self, fileobj: IO[bytes], extension: str) -> None:
        """Corrupted-file detection: the magic bytes matched, but does the
        file actually parse structurally? Leaves `fileobj`'s position
        unspecified — callers must seek back to 0 before reuse."""

        try:
            if extension == ".pdf":
                self._validate_pdf_structure(fileobj)
            else:  # .docx / .pptx — OOXML is a zip archive
                self._validate_zip_structure(fileobj)
        except (zipfile.BadZipFile, OSError) as exc:
            raise CorruptedFileError(f"File failed structural validation: {exc}") from exc

    @staticmethod
    def _validate_pdf_structure(fileobj: IO[bytes]) -> None:
        fileobj.seek(0, 2)  # end
        size = fileobj.tell()
        fileobj.seek(max(0, size - 1024))
        tail = fileobj.read()
        if b"%%EOF" not in tail:
            raise CorruptedFileError("PDF is missing its end-of-file marker.")

    @staticmethod
    def _validate_zip_structure(fileobj: IO[bytes]) -> None:
        fileobj.seek(0)
        with zipfile.ZipFile(fileobj) as archive:
            first_bad = archive.testzip()
            if first_bad is not None:
                raise CorruptedFileError(f"Archive member '{first_bad}' is corrupted.")
