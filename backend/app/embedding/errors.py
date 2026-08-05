"""Semantic-indexing errors.

Subclass `IngestionError` so the worker's existing transient-vs-permanent retry
logic (Phase 3B) applies unchanged to indexing failures.
"""

from __future__ import annotations

from app.ingestion.errors import IngestionError


class IndexingError(IngestionError):
    """Base class for semantic-indexing failures. Permanent by default."""

    reason_code = "indexing_error"


class EmbeddingValidationError(IndexingError):
    """An embedding failed validation: wrong dimension, NaN, zero vector,
    inconsistent sparse terms, or a checksum mismatch (brief §11)."""

    reason_code = "embedding_validation_error"


class ProviderUnavailableError(IndexingError):
    """The embedding provider could not be constructed (missing extra, missing
    model weights). Permanent: retrying loads the same missing dependency."""

    reason_code = "embedding_provider_unavailable"


class EmbeddingGenerationError(IngestionError):
    """The provider failed while embedding a batch. Transient: an OOM or a
    device hiccup often succeeds on retry with the same input (brief §7)."""

    reason_code = "embedding_generation_error"
    transient = True
