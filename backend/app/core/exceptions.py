"""Centralized exception handling and the canonical error response shape.

docs/02_TRD.md §6 mandates a consistent error body:

    {"error": {"code": str, "message": str}}

No bare stack traces or framework default error pages reach the client. This
module defines the application's base exception hierarchy and the handlers that
translate exceptions (ours, FastAPI's validation errors, and anything
unhandled) into that shape.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger

_logger = get_logger(__name__)


class AppError(Exception):
    """Base class for expected, domain-level errors.

    Carries a stable machine-readable `code`, a client-safe `message`, and an
    HTTP `status_code`. Subclasses in later phases (e.g. governance/lifecycle
    conflicts → 409) set their own defaults; Phase 1 ships only the base.
    """

    code: str = "internal_error"
    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


class NotFoundError(AppError):
    """A referenced resource does not exist (404)."""

    code = "not_found"
    status_code = status.HTTP_404_NOT_FOUND


class ConflictError(AppError):
    """A request conflicts with the current resource state (409)."""

    code = "conflict"
    status_code = status.HTTP_409_CONFLICT


class IllegalTransitionError(ConflictError):
    """A lifecycle transition is not permitted (409). See app.governance.lifecycle."""

    code = "illegal_transition"


class UnauthorizedError(AppError):
    """No valid actor could be identified (401)."""

    code = "unauthorized"
    status_code = status.HTTP_401_UNAUTHORIZED


class ForbiddenError(AppError):
    """The actor lacks permission for this action (403)."""

    code = "forbidden"
    status_code = status.HTTP_403_FORBIDDEN


class FileValidationError(AppError):
    """Base class for upload validation failures (400) — Phase 3A brief §3.

    Raised by app.services.validate_document_service before any storage or
    database write happens, so a rejected upload never touches MinIO or
    creates an orphaned row.
    """

    code = "file_validation_error"
    status_code = status.HTTP_400_BAD_REQUEST


class UnsupportedFileTypeError(FileValidationError):
    """Extension, declared MIME type, or sniffed content type is not one of
    PDF/DOCX/PPTX, or the three disagree with each other."""

    code = "unsupported_file_type"


class FileTooLargeError(FileValidationError):
    code = "file_too_large"


class FileTooSmallError(FileValidationError):
    code = "file_too_small"


class EmptyFileError(FileValidationError):
    code = "empty_file"


class CorruptedFileError(FileValidationError):
    """The file's magic bytes match an allowed type, but its internal
    structure fails to parse (truncated PDF, broken zip for DOCX/PPTX)."""

    code = "corrupted_file"


class InvalidFilenameError(FileValidationError):
    """Path traversal, reserved device names, double extensions, unsafe
    characters — see app.services.validate_document_service."""

    code = "invalid_filename"


class DuplicateDocumentError(ConflictError):
    """An identical file (by SHA-256) already exists (409) — Phase 3A brief
    §5. Carries the conflicting version's id so the client can act on it."""

    code = "duplicate_document"

    def __init__(self, message: str, *, existing_version_id: str) -> None:
        super().__init__(message)
        self.existing_version_id = existing_version_id


def _error_body(code: str, message: str) -> dict[str, Any]:
    return {"error": {"code": code, "message": message}}


def _render(code: str, message: str, status_code: int) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=_error_body(code, message))


def register_exception_handlers(app: FastAPI) -> None:
    """Wire the application's exception handlers onto `app`."""

    @app.exception_handler(AppError)
    async def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        # Domain errors are expected; log at warning, not error.
        _logger.warning("app error: %s", exc.message, extra={"error_code": exc.code})
        return _render(exc.code, exc.message, exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Surface the first validation problem in a stable, non-leaky shape.
        detail = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(p) for p in detail.get("loc", [])) or "request"
        message = f"{loc}: {detail.get('msg', 'invalid request')}"
        return _render("validation_error", message, status.HTTP_400_BAD_REQUEST)

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        # Map Starlette/FastAPI HTTPExceptions (404s, etc.) into our shape.
        code = {
            status.HTTP_401_UNAUTHORIZED: "unauthorized",
            status.HTTP_403_FORBIDDEN: "forbidden",
            status.HTTP_404_NOT_FOUND: "not_found",
            status.HTTP_409_CONFLICT: "conflict",
        }.get(exc.status_code, "http_error")
        message = exc.detail if isinstance(exc.detail, str) else "request failed"
        return _render(code, message, exc.status_code)

    @app.exception_handler(Exception)
    async def _handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        # Last resort: never leak internals. Full detail goes to logs only.
        _logger.exception("unhandled exception", exc_info=exc)
        return _render(
            "internal_error",
            "An unexpected error occurred.",
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
