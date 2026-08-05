"""Embedding validation (brief §11).

An invalid embedding is worse than a missing one: a missing embedding is
obviously not indexed, while a NaN or zero vector silently poisons every future
similarity search. Everything here rejects rather than repairs.
"""

from __future__ import annotations

import math

from app.core.config import EmbeddingSettings
from app.embedding.errors import EmbeddingValidationError
from app.embedding.provider import EmbeddingResult

# A unit-normalized vector should have |‖v‖ - 1| below this.
_NORM_TOLERANCE = 1e-3


def validate_embedding(
    result: EmbeddingResult,
    *,
    settings: EmbeddingSettings,
    expected_checksum: str | None = None,
    actual_checksum: str | None = None,
) -> None:
    """Raise `EmbeddingValidationError` if `result` is not safely indexable."""

    _validate_dense(result.dense, settings)
    _validate_sparse(result.sparse, settings)

    if expected_checksum is not None and expected_checksum != actual_checksum:
        raise EmbeddingValidationError(
            "Embedding checksum mismatch: the text embedded is not the text expected."
        )


def _validate_dense(dense: list[float], settings: EmbeddingSettings) -> None:
    if len(dense) != settings.dense_dim:
        raise EmbeddingValidationError(
            f"Dense embedding has {len(dense)} dimensions, expected {settings.dense_dim}."
        )
    if any(math.isnan(x) or math.isinf(x) for x in dense):
        raise EmbeddingValidationError("Dense embedding contains NaN or infinite values.")

    norm = math.sqrt(sum(x * x for x in dense))
    if norm == 0.0:
        raise EmbeddingValidationError("Dense embedding is a zero vector.")
    if settings.normalize and abs(norm - 1.0) > _NORM_TOLERANCE:
        raise EmbeddingValidationError(f"Dense embedding is not unit-normalized (norm={norm:.6f}).")


def _validate_sparse(sparse: dict[int, float], settings: EmbeddingSettings) -> None:
    if not sparse:
        # A chunk with no lexical signal at all cannot participate in the sparse
        # leg — it would be silently invisible to exact-term queries (PRD §10.2).
        raise EmbeddingValidationError("Sparse embedding is empty.")

    if len(sparse) > settings.max_sparse_terms:
        raise EmbeddingValidationError(
            f"Sparse embedding has {len(sparse)} terms, exceeding the pgvector "
            f"HNSW limit of {settings.max_sparse_terms}."
        )

    for term, weight in sparse.items():
        if not 0 <= term < settings.sparse_dim:
            raise EmbeddingValidationError(
                f"Sparse term id {term} is outside the vocabulary [0, {settings.sparse_dim})."
            )
        if math.isnan(weight) or math.isinf(weight):
            raise EmbeddingValidationError("Sparse embedding contains NaN or infinite weights.")
        if weight <= 0.0:
            raise EmbeddingValidationError(
                f"Sparse embedding has a non-positive weight for term {term}."
            )
