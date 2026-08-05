"""DoclingParser — the IBM-Docling adapter behind the `DocumentParser` interface.

This is the ONLY module in the codebase that knows Docling exists (brief §1).
It converts a raw file into a `DoclingDocument` and maps that into CampusAtlas's
own `NormalizedDocument`. Two concerns are deliberately separated:

  * `build_normalized_document` — a PURE mapping from `DoclingDocument` to
    `NormalizedDocument`. It touches only `docling_core` (lightweight types, no
    ML), so it is fully unit-testable by constructing a `DoclingDocument` with
    the builder API — no model inference, no real file.
  * `DoclingParser.parse` — the heavy path: it lazily imports Docling's
    `DocumentConverter` (which pulls the ML stack) and runs conversion in a
    worker thread (Docling is synchronous and CPU-bound; ADR-002 keeps the event
    loop free). It also owns the OCR decision (brief §11) and turns Docling
    failures into typed `IngestionError`s.
"""

from __future__ import annotations

import asyncio
from functools import lru_cache

from docling_core.types.doc import DoclingDocument
from docling_core.types.doc.document import (
    ListItem as DoclingListItem,
)
from docling_core.types.doc.document import (
    PictureItem,
    SectionHeaderItem,
    TableItem,
    TextItem,
    TitleItem,
)
from docling_core.types.doc.labels import DocItemLabel

from app.core.logging import get_logger
from app.ingestion.errors import (
    CorruptedDocumentError,
    EmptyDocumentError,
    EncryptedDocumentError,
    OCRError,
    ParserError,
)
from app.ingestion.normalized import (
    BoundingBox,
    Footnote,
    Heading,
    Image,
    ListBlock,
    ListItem,
    NormalizedDocument,
    PageInfo,
    Paragraph,
    Reference,
    Section,
    Table,
)
from app.ingestion.parser import DocumentParser, OcrMode, ParseSource

_logger = get_logger(__name__)

_PARSER_NAME = "docling"

# Labels that are page furniture (repeated running heads/feet) — noise, dropped.
_FURNITURE_LABELS = {DocItemLabel.PAGE_HEADER, DocItemLabel.PAGE_FOOTER}

# Below this many characters from a no-OCR PDF pass, we assume the PDF is scanned
# and (in AUTO mode) retry with OCR (brief §11 — OCR only when necessary).
_OCR_TEXT_THRESHOLD = 32

_EXTENSION_TO_FORMAT = {".pdf": "pdf", ".docx": "docx", ".pptx": "pptx"}


class DoclingParser(DocumentParser):
    def __init__(self, *, ocr_mode: OcrMode = OcrMode.AUTO, ocr_languages: list[str] | None = None):
        self._ocr_mode = ocr_mode
        self._ocr_languages = ocr_languages or ["en"]

    @property
    def name(self) -> str:
        return _PARSER_NAME

    @property
    def version(self) -> str:
        return _docling_version()

    async def parse(self, source: ParseSource) -> NormalizedDocument:
        fmt = _EXTENSION_TO_FORMAT.get(source.extension)
        if fmt is None:  # pragma: no cover - guarded upstream by upload validation
            raise ParserError(f"Docling parser cannot handle extension {source.extension!r}.")

        is_pdf = fmt == "pdf"
        # OCR decision (brief §11): PDFs may be scanned; office formats already
        # carry a text layer and never need OCR.
        force_ocr = is_pdf and self._ocr_mode is OcrMode.FORCE
        first_ocr = force_ocr  # AUTO/OFF start without OCR

        dl_doc = await asyncio.to_thread(self._convert, source, do_ocr=first_ocr)
        ocr_used = force_ocr

        if is_pdf and self._ocr_mode is OcrMode.AUTO and _text_length(dl_doc) < _OCR_TEXT_THRESHOLD:
            _logger.info(
                "no text layer detected — retrying parse with OCR",
                extra={"source_filename": source.filename},
            )
            dl_doc = await asyncio.to_thread(self._convert, source, do_ocr=True)
            ocr_used = True

        normalized = build_normalized_document(dl_doc, ocr_used=ocr_used)
        normalized.parser_name = self.name
        normalized.parser_version = self.version
        if not normalized.iter_elements() and not normalized.pages:
            raise EmptyDocumentError("Docling produced no content for this document.")
        return normalized

    def _convert(self, source: ParseSource, *, do_ocr: bool) -> DoclingDocument:
        """Synchronous Docling conversion (runs in a worker thread). Imports the
        heavy converter lazily and classifies failures into typed errors."""

        from io import BytesIO

        from docling.datamodel.base_models import DocumentStream, InputFormat
        from docling.datamodel.document import ConversionStatus
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        from docling.document_converter import DocumentConverter, PdfFormatOption

        pdf_options = PdfPipelineOptions(do_ocr=do_ocr, do_table_structure=True)
        converter = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_options)}
        )
        stream = DocumentStream(name=source.filename, stream=BytesIO(source.content))
        try:
            result = converter.convert(stream, raises_on_error=False)
        except Exception as exc:  # noqa: BLE001 — normalize every backend failure
            raise _classify_conversion_error(exc) from exc

        if result.status not in (ConversionStatus.SUCCESS, ConversionStatus.PARTIAL_SUCCESS):
            messages = "; ".join(str(e.error_message) for e in (result.errors or []))
            raise _classify_conversion_error(RuntimeError(messages or result.status.value))
        return result.document


@lru_cache(maxsize=1)
def _docling_version() -> str:
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version("docling")
    except PackageNotFoundError:  # pragma: no cover
        return "unknown"


def _classify_conversion_error(exc: Exception) -> ParserError:
    text = str(exc).lower()
    if "password" in text or "encrypt" in text:
        return EncryptedDocumentError("The document is encrypted or password-protected.")
    if "ocr" in text or "tesseract" in text or "easyocr" in text:
        return OCRError(f"OCR failed: {exc}")
    return CorruptedDocumentError(f"The document could not be parsed: {exc}")


# ---------------------------------------------------------------------------
# Pure mapping: DoclingDocument -> NormalizedDocument (unit-testable)
# ---------------------------------------------------------------------------


def build_normalized_document(
    dl_doc: DoclingDocument, *, ocr_used: bool = False
) -> NormalizedDocument:
    """Map a `DoclingDocument` into a `NormalizedDocument`, preserving hierarchy,
    reading order, page mapping, tables, and list nesting."""

    pages = [
        PageInfo(
            page_number=page_no,
            width=_maybe(page.size, "width"),
            height=_maybe(page.size, "height"),
        )
        for page_no, page in sorted(dl_doc.pages.items())
    ]

    builder = _SectionTreeBuilder()
    order = 0
    for item, _level in dl_doc.iterate_items(with_groups=False):
        element = _map_item(dl_doc, item, reading_order=order)
        if element is _SECTION_HEADING:
            builder.open_section(
                heading_text=getattr(item, "text", "") or "",
                level=getattr(item, "level", 1) or 1,
            )
            order += 1
        elif element is not None:
            builder.add_element(element)
            order += 1

    return NormalizedDocument(
        pages=pages,
        sections=builder.finish(),
        ocr_used=ocr_used,
    )


# Sentinel returned by _map_item when the item opened a section rather than
# producing a content element.
_SECTION_HEADING = object()


def _map_item(dl_doc: DoclingDocument, item: object, *, reading_order: int) -> object | None:
    if isinstance(item, SectionHeaderItem):
        return _SECTION_HEADING
    if isinstance(item, TableItem):
        return _map_table(dl_doc, item, reading_order)
    if isinstance(item, PictureItem):
        return Image(
            reading_order=reading_order,
            page_number=_page_of(item),
            bbox=_bbox_of(item),
            caption=item.caption_text(dl_doc) or None,
        )
    if isinstance(item, TitleItem):
        # A title acts as the document's top-level heading (TitleItem is a
        # TextItem subclass, so it must be matched before the TextItem branch).
        return Heading(
            text=item.text,
            level=1,
            reading_order=reading_order,
            page_number=_page_of(item),
            bbox=_bbox_of(item),
        )
    if isinstance(item, DoclingListItem):
        return _map_list_item(item, reading_order)
    if isinstance(item, TextItem):
        return _map_text(item, reading_order)
    return None


def _map_text(item: TextItem, reading_order: int) -> Paragraph | Footnote | Reference | None:
    label = item.label
    if label in _FURNITURE_LABELS:
        return None
    common = {
        "reading_order": reading_order,
        "page_number": _page_of(item),
        "bbox": _bbox_of(item),
    }
    if label is DocItemLabel.FOOTNOTE:
        return Footnote(text=item.text, **common)
    if label is DocItemLabel.REFERENCE:
        return Reference(text=item.text, **common)
    # Everything else with text (paragraph/text/caption/code/formula/unknown) is
    # kept as a paragraph rather than dropped.
    return Paragraph(text=item.text, **common)


def _map_list_item(item: DoclingListItem, reading_order: int) -> ListBlock:
    return ListBlock(
        reading_order=reading_order,
        page_number=_page_of(item),
        bbox=_bbox_of(item),
        ordered=bool(getattr(item, "enumerated", False)),
        items=[ListItem(text=item.text)],
    )


def _map_table(dl_doc: DoclingDocument, item: TableItem, reading_order: int) -> Table:
    data = item.data
    num_rows = int(getattr(data, "num_rows", 0) or 0)
    num_cols = int(getattr(data, "num_cols", 0) or 0)
    grid = [["" for _ in range(num_cols)] for _ in range(num_rows)]
    has_header_row = False
    for cell in getattr(data, "table_cells", []) or []:
        text = cell.text or ""
        for r in range(cell.start_row_offset_idx, min(cell.end_row_offset_idx, num_rows)):
            for c in range(cell.start_col_offset_idx, min(cell.end_col_offset_idx, num_cols)):
                grid[r][c] = text
        if getattr(cell, "column_header", False) and cell.start_row_offset_idx == 0:
            has_header_row = True

    headers: list[str] = []
    rows = grid
    if has_header_row and grid:
        headers = grid[0]
        rows = grid[1:]

    return Table(
        reading_order=reading_order,
        page_number=_page_of(item),
        bbox=_bbox_of(item),
        headers=headers,
        rows=rows,
        num_rows=num_rows,
        num_cols=num_cols,
        caption=item.caption_text(dl_doc) or None,
    )


class _SectionTreeBuilder:
    """Builds the hierarchical section tree from a linear item stream, using
    heading levels to open/close sections (brief §6 — never flatten).

    Content that appears before the first heading goes into an implicit,
    untitled "preamble" section. The preamble is a sibling of the real sections,
    never their ancestor — so a top-level heading stays top-level even when a
    document opens with a title or a stray paragraph.
    """

    def __init__(self) -> None:
        self._roots: list[Section] = []
        self._stack: list[Section] = []  # only heading-opened sections
        self._preamble: Section | None = None
        self._list_buffer: ListBlock | None = None

    def open_section(self, *, heading_text: str, level: int) -> None:
        self._flush_list()
        section = Section(section_path="", heading_text=heading_text, level=level)
        while self._stack and self._stack[-1].level >= level:
            self._stack.pop()
        if self._stack:
            self._stack[-1].subsections.append(section)
        else:
            self._roots.append(section)
        self._stack.append(section)

    def add_element(self, element: object) -> None:
        # Merge consecutive list blocks into one list (Docling emits one item
        # per list entry) so nesting/order is preserved (brief §8).
        if isinstance(element, ListBlock):
            if self._list_buffer is None:
                self._list_buffer = element
            else:
                self._list_buffer.items.extend(element.items)
            return
        self._flush_list()
        self._current().elements.append(element)  # type: ignore[arg-type]

    def finish(self) -> list[Section]:
        self._flush_list()
        return self._roots

    def _flush_list(self) -> None:
        if self._list_buffer is not None:
            buffered = self._list_buffer
            self._list_buffer = None
            self._current().elements.append(buffered)

    def _current(self) -> Section:
        if self._stack:
            return self._stack[-1]
        # Content before any heading → an untitled preamble section (a root
        # sibling, not pushed onto the heading stack).
        if self._preamble is None:
            self._preamble = Section(section_path="", heading_text=None, level=0)
            self._roots.append(self._preamble)
        return self._preamble


# --- small helpers ----------------------------------------------------------


def _page_of(item: object) -> int | None:
    prov = getattr(item, "prov", None)
    if prov:
        return prov[0].page_no
    return None


def _bbox_of(item: object) -> BoundingBox | None:
    prov = getattr(item, "prov", None)
    if not prov:
        return None
    box = prov[0].bbox
    return BoundingBox(left=box.l, top=box.t, right=box.r, bottom=box.b)


def _text_length(dl_doc: DoclingDocument) -> int:
    total = 0
    for item, _level in dl_doc.iterate_items(with_groups=False):
        text = getattr(item, "text", None)
        if text:
            total += len(text)
    return total


def _maybe(obj: object, attr: str) -> float | None:
    value = getattr(obj, attr, None)
    return float(value) if value is not None else None
