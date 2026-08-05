"""ChunkValidationService — corpus quality gate (brief §13, §15).

Records every validation failure (logged + surfaced in metrics) and refuses to
let a document through with zero usable chunks.
"""

from __future__ import annotations

from app.chunking.errors import NoChunksProducedError
from app.chunking.types import PlannedChunk
from app.chunking.validator import ChunkValidator, ValidationResult
from app.core.config import ChunkingSettings
from app.core.logging import get_logger

_logger = get_logger(__name__)


class ChunkValidationService:
    def __init__(self, settings: ChunkingSettings) -> None:
        self._validator = ChunkValidator(settings)

    def validate(self, chunks: list[PlannedChunk], *, document_version_id: str) -> ValidationResult:
        result = self._validator.validate(chunks)

        for issue in result.issues:
            # Never log chunk content (brief §19) — code + id + reason only.
            _logger.warning(
                "chunk validation failure",
                extra={
                    "document_version_id": document_version_id,
                    "chunk_id": str(issue.chunk_id),
                    "validation_code": issue.code.value,
                    "detail": issue.detail,
                    "dropped": issue.dropped,
                },
            )

        if not result.valid:
            raise NoChunksProducedError(
                f"No chunk survived validation ({len(result.issues)} failures)."
            )
        return result
