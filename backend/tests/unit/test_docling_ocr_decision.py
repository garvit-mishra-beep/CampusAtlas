"""OCR decision + error-classification tests for DoclingParser (brief §11, §16).

These exercise the parser's control flow without the heavy ML stack: the actual
Docling conversion (`_convert`) is monkeypatched to return a lightweight
`DoclingDocument` (docling_core only), so we can assert *when* OCR is triggered
and *how* backend failures are classified — no model downloads, no real files.
"""

from __future__ import annotations

import pytest

from tests.conftest import DOCLING_CORE_AVAILABLE

pytestmark = pytest.mark.skipif(not DOCLING_CORE_AVAILABLE, reason="docling_core not installed")


def _dl_doc(text: str):
    from docling_core.types.doc import DoclingDocument
    from docling_core.types.doc.labels import DocItemLabel

    doc = DoclingDocument(name="s")
    if text:
        doc.add_text(label=DocItemLabel.TEXT, text=text)
    return doc


def _source(extension: str = ".pdf"):
    from app.ingestion.parser import ParseSource

    return ParseSource(
        content=b"x", filename=f"f{extension}", mime_type="application/pdf", extension=extension
    )


def _patch_convert(parser, doc):
    calls: list[bool] = []

    def fake_convert(source, *, do_ocr):  # noqa: ANN001
        calls.append(do_ocr)
        return doc

    parser._convert = fake_convert  # type: ignore[method-assign]
    return calls


async def test_auto_triggers_ocr_when_no_text_layer() -> None:
    from app.ingestion.docling_parser import DoclingParser
    from app.ingestion.parser import OcrMode

    parser = DoclingParser(ocr_mode=OcrMode.AUTO)
    calls = _patch_convert(parser, _dl_doc("hi"))  # < threshold → scanned
    result = await parser.parse(_source(".pdf"))
    assert calls == [False, True]  # first no-OCR, then OCR retry
    assert result.ocr_used is True


async def test_auto_skips_ocr_when_text_present() -> None:
    from app.ingestion.docling_parser import DoclingParser
    from app.ingestion.parser import OcrMode

    parser = DoclingParser(ocr_mode=OcrMode.AUTO)
    calls = _patch_convert(parser, _dl_doc("A digital PDF with plenty of real text content."))
    result = await parser.parse(_source(".pdf"))
    assert calls == [False]  # no OCR retry needed
    assert result.ocr_used is False


async def test_force_always_ocrs() -> None:
    from app.ingestion.docling_parser import DoclingParser
    from app.ingestion.parser import OcrMode

    parser = DoclingParser(ocr_mode=OcrMode.FORCE)
    calls = _patch_convert(parser, _dl_doc("plenty of text here already present"))
    result = await parser.parse(_source(".pdf"))
    assert calls == [True]
    assert result.ocr_used is True


async def test_off_never_ocrs_even_when_scanned() -> None:
    from app.ingestion.docling_parser import DoclingParser
    from app.ingestion.parser import OcrMode

    parser = DoclingParser(ocr_mode=OcrMode.OFF)
    calls = _patch_convert(parser, _dl_doc("hi"))  # scanned, but OCR is off
    result = await parser.parse(_source(".pdf"))
    assert calls == [False]  # no OCR retry despite low text
    assert result.ocr_used is False


async def test_docx_never_ocrs() -> None:
    from app.ingestion.docling_parser import DoclingParser
    from app.ingestion.parser import OcrMode

    parser = DoclingParser(ocr_mode=OcrMode.AUTO)
    calls = _patch_convert(parser, _dl_doc("short"))
    await parser.parse(_source(".docx"))
    assert calls == [False]  # office formats have a text layer; no OCR path


def test_error_classification() -> None:
    from app.ingestion.docling_parser import _classify_conversion_error
    from app.ingestion.errors import (
        CorruptedDocumentError,
        EncryptedDocumentError,
        OCRError,
    )

    assert isinstance(
        _classify_conversion_error(RuntimeError("PDF requires a password")),
        EncryptedDocumentError,
    )
    assert isinstance(_classify_conversion_error(RuntimeError("easyocr failed")), OCRError)
    assert isinstance(
        _classify_conversion_error(RuntimeError("unexpected EOF")), CorruptedDocumentError
    )
