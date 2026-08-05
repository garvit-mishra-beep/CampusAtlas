"""Parser factory — selects the configured `DocumentParser` implementation.

The one place a concrete parser is named. Everything else depends on the
`DocumentParser` interface (brief §1), so switching parsers is a change here and
nowhere else. The concrete adapter is imported lazily so importing this module
(and the whole app) never drags in Docling's heavy dependency tree — only a
process that actually parses (the worker) pays that cost.
"""

from __future__ import annotations

from app.core.config import Settings
from app.ingestion.parser import DocumentParser, OcrMode


def create_parser(settings: Settings) -> DocumentParser:
    backend = settings.ingestion.parser_backend.lower()
    if backend == "docling":
        from app.ingestion.docling_parser import DoclingParser

        languages = [
            lang.strip() for lang in settings.ingestion.ocr_languages.split(",") if lang.strip()
        ]
        return DoclingParser(
            ocr_mode=OcrMode(settings.ingestion.ocr_mode.lower()),
            ocr_languages=languages,
        )
    raise ValueError(f"Unknown parser backend: {settings.ingestion.parser_backend!r}")
