"""Quality validation (brief §14) — reject or flag unusable parses.

Runs on the normalized result, after parsing + text normalization. Turns "the
parser returned something" into "the parser returned something usable", raising
a typed `IngestionError` (persisted as the failure reason) when it did not.
Encrypted / corrupted / unreadable inputs are detected earlier by the parser
itself; this gate catches the subtler failures: empty output, almost-no-text,
and broken reading order (brief §10, §14).
"""

from __future__ import annotations

from app.ingestion.errors import (
    EmptyDocumentError,
    InsufficientTextError,
    MalformedStructureError,
)
from app.ingestion.normalized import NormalizedDocument

# Below this many characters of body text, a document is treated as effectively
# empty (a scan that OCR failed on, a cover page only, etc.). Tunable via
# IngestionSettings.min_text_chars.
DEFAULT_MIN_TEXT_CHARS = 32


def validate_document_quality(doc: NormalizedDocument, *, min_text_chars: int) -> None:
    """Raise if `doc` is not usable downstream. Returns None when it passes."""

    elements = doc.iter_elements()
    sections = doc.iter_sections()
    if not elements and not sections:
        raise EmptyDocumentError("Parsed document has no content elements.")

    text_len = doc.text_length()
    if text_len == 0:
        raise EmptyDocumentError("Parsed document contains no text.")
    if text_len < min_text_chars:
        raise InsufficientTextError(
            f"Parsed document has only {text_len} characters of text "
            f"(minimum {min_text_chars})."
        )

    _validate_reading_order(doc)


def _validate_reading_order(doc: NormalizedDocument) -> None:
    """Reading order must be coherent (brief §10): monotonically increasing, and
    page numbers must not run backwards (the signature of interleaved
    multi-column extraction)."""

    ordered = doc.iter_elements()
    last_order = -1
    last_page = 0
    for el in ordered:
        if el.reading_order <= last_order:
            raise MalformedStructureError(
                "Reading order is not strictly increasing — parser output is "
                "malformed or multi-column text was interleaved."
            )
        last_order = el.reading_order
        if el.page_number is not None:
            if el.page_number < last_page:
                raise MalformedStructureError(
                    "Page numbers run backwards in reading order — likely "
                    "interleaved multi-column extraction (brief §10)."
                )
            last_page = el.page_number
