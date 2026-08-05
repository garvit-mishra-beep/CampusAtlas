"""Chunking errors.

Subclass `IngestionError` so the ingestion worker's existing transient-vs-
permanent retry logic (Phase 3B, brief §20) applies unchanged to chunking
failures.
"""

from __future__ import annotations

from app.ingestion.errors import IngestionError


class ChunkingError(IngestionError):
    """Base class for chunking failures. Permanent — a retry chunks the same
    structure and fails identically."""

    reason_code = "chunking_error"


class NoChunksProducedError(ChunkingError):
    """The document produced no chunk that survived validation (brief §13)."""

    reason_code = "no_chunks_produced"
