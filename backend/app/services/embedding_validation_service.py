"""ValidationService (brief §15) — the gate every embedding passes before it is
allowed into the index.

Rejects rather than repairs: a NaN or zero vector that reaches the index poisons
every future similarity search silently, which is far worse than a chunk that is
visibly missing.
"""

from __future__ import annotations

from app.core.config import EmbeddingSettings
from app.embedding.provider import EmbeddingResult
from app.embedding.validation import validate_embedding


class EmbeddingValidationService:
    def __init__(self, settings: EmbeddingSettings) -> None:
        self._settings = settings

    def validate(
        self,
        result: EmbeddingResult,
        *,
        expected_checksum: str | None = None,
        actual_checksum: str | None = None,
    ) -> None:
        """Raise `EmbeddingValidationError` if `result` is not safely indexable."""
        validate_embedding(
            result,
            settings=self._settings,
            expected_checksum=expected_checksum,
            actual_checksum=actual_checksum,
        )
