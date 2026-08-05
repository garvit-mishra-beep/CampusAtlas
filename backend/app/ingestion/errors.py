"""Ingestion error hierarchy.

Distinct from `app.core.exceptions.AppError` (which maps to HTTP responses):
ingestion runs in the ARQ worker, off the request path, so these carry a
machine-readable `reason_code` (persisted to `document_versions.processing_error`
and surfaced in logs, brief §16) and a `transient` flag that tells the worker
whether to retry (brief §20: "Retry transient failures. Mark permanent
failures.").
"""

from __future__ import annotations


class IngestionError(Exception):
    """Base class for all parsing/normalization failures."""

    reason_code: str = "ingestion_error"
    # Transient errors (network blips, timeouts) are worth retrying; permanent
    # ones (encrypted, corrupted, empty) will fail identically on every retry.
    transient: bool = False

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


# --- permanent failures (do not retry) --------------------------------------


class ParserError(IngestionError):
    """The parser could not produce a usable document."""

    reason_code = "parser_error"


class EncryptedDocumentError(ParserError):
    """The file is password-protected / encrypted and cannot be read (brief §14)."""

    reason_code = "encrypted_document"


class CorruptedDocumentError(ParserError):
    """The file is structurally broken / truncated (brief §14)."""

    reason_code = "corrupted_document"


class UnreadableDocumentError(ParserError):
    """The parser opened the file but extracted nothing usable (brief §14)."""

    reason_code = "unreadable_document"


class EmptyDocumentError(ParserError):
    """The document contains no text at all (brief §14)."""

    reason_code = "empty_document"


class InsufficientTextError(ParserError):
    """The document has almost no text — below the usable threshold (brief §14)."""

    reason_code = "insufficient_text"


class MalformedStructureError(ParserError):
    """Parser output failed structural validation, e.g. no reading order,
    interleaved multi-column text (brief §10, §14)."""

    reason_code = "malformed_structure"


class UnsupportedStructureError(ParserError):
    """The document uses a structure the pipeline cannot represent (brief §16)."""

    reason_code = "unsupported_structure"


class OCRError(ParserError):
    """OCR was required but failed (brief §16). Permanent: a re-run OCRs the
    same unreadable pixels."""

    reason_code = "ocr_error"


# --- transient failures (retry) ---------------------------------------------


class TransientIngestionError(IngestionError):
    transient = True
    reason_code = "transient_error"


class StorageDownloadError(TransientIngestionError):
    """The source file could not be fetched from object storage — may be a
    transient network/availability issue, worth a retry (brief §20)."""

    reason_code = "storage_download_error"


class ParseTimeoutError(TransientIngestionError):
    """Parsing exceeded its time budget (brief §16). Retried once in case of a
    transient resource contention before being marked failed."""

    reason_code = "parse_timeout"
