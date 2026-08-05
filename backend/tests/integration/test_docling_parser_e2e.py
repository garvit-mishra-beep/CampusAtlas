"""End-to-end DoclingParser test — a REAL Docling conversion (brief §1, §3, §7).

Builds a minimal but valid DOCX (OOXML) and runs it through the full
`DoclingParser.parse` path: real `DocumentConverter`, real mapping, into a
`NormalizedDocument`. DOCX is used (not PDF) so no ML layout models download —
the test stays fast and offline. Skipped unless the full Docling stack is
installed (the `parsing` extra); CI runs the lighter mapping/OCR tests instead.
"""

from __future__ import annotations

import io
import zipfile

import pytest

from tests.conftest import DOCLING_AVAILABLE

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not DOCLING_AVAILABLE, reason="full docling stack not installed"),
]

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _minimal_docx() -> bytes:
    def cell(text: str) -> str:
        return (
            '<w:tc><w:tcPr><w:tcW w:w="2000" w:type="dxa"/></w:tcPr>'
            f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:tc>"
        )

    def row(*cells: str) -> str:
        return "<w:tr>" + "".join(cell(c) for c in cells) + "</w:tr>"

    table = (
        '<w:tbl><w:tblPr><w:tblW w:w="4000" w:type="dxa"/></w:tblPr>'
        '<w:tblGrid><w:gridCol w:w="2000"/><w:gridCol w:w="2000"/></w:tblGrid>'
        + row("Course", "Min")
        + row("Math", "75")
        + "</w:tbl>"
    )
    document = (
        f'<?xml version="1.0"?><w:document xmlns:w="{_W}"><w:body>'
        "<w:p><w:r><w:t>Students must maintain 75 percent attendance.</w:t></w:r></w:p>"
        f"{table}</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'
    )
    rels = (
        '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document)
    return buf.getvalue()


async def test_real_docling_parse_of_docx() -> None:
    from app.ingestion.docling_parser import DoclingParser
    from app.ingestion.normalized import Table
    from app.ingestion.parser import OcrMode, ParseSource

    source = ParseSource(
        content=_minimal_docx(),
        filename="policy.docx",
        mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        extension=".docx",
    )
    normalized = await DoclingParser(ocr_mode=OcrMode.OFF).parse(source)

    assert normalized.parser_name == "docling"
    assert normalized.parser_version  # a real version string
    assert normalized.ocr_used is False
    assert normalized.paragraph_count >= 1
    assert "attendance" in " ".join(
        el.text for el in normalized.iter_elements() if hasattr(el, "text")
    )
    # The table survived as a real table (brief §7), not flattened to text.
    tables = [el for el in normalized.iter_elements() if isinstance(el, Table)]
    assert len(tables) == 1
    assert tables[0].headers == ["Course", "Min"]
    assert tables[0].rows == [["Math", "75"]]
