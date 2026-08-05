"""NormalizeDocumentService — the parser-agnostic normalization pass (brief §13).

Takes a freshly-parsed `NormalizedDocument` and returns a cleaned copy:
  * every text field run through app.ingestion.normalization (unicode, invisible
    chars, whitespace, hyphenation, bullets) — form only, never meaning;
  * a dotted `section_path` assigned to every section (e.g. "2.1.3"), which the
    future chunker/citation layer needs (docs/04 §1.3);
  * a single global, strictly-increasing `reading_order` across all elements,
    so downstream code and the quality gate can rely on it (brief §10).

Deliberately parser-agnostic: it operates on the internal model, so it applies
identically no matter which parser produced the document.
"""

from __future__ import annotations

from app.ingestion.normalization import (
    normalize_block,
    normalize_list_item,
)
from app.ingestion.normalized import (
    Footnote,
    Heading,
    Image,
    ListBlock,
    ListItem,
    NormalizedDocument,
    Paragraph,
    Reference,
    Section,
    Table,
)


class NormalizeDocumentService:
    def normalize(self, document: NormalizedDocument) -> NormalizedDocument:
        """Return a normalized deep copy of `document` (input is not mutated)."""

        doc = document.model_copy(deep=True)
        order = _Counter()
        for index, section in enumerate(doc.sections, start=1):
            self._normalize_section(section, path=str(index), order=order)
        return doc

    def _normalize_section(self, section: Section, *, path: str, order: _Counter) -> None:
        section.section_path = path
        if section.heading_text is not None:
            section.heading_text = normalize_block(section.heading_text) or None

        for element in section.elements:
            element.reading_order = order.next()
            self._normalize_element(element)

        for index, sub in enumerate(section.subsections, start=1):
            self._normalize_section(sub, path=f"{path}.{index}", order=order)

    def _normalize_element(self, element: object) -> None:
        if isinstance(element, Paragraph | Heading):
            element.text = normalize_block(element.text)
        elif isinstance(element, Footnote):
            element.text = normalize_block(element.text)
            if element.marker is not None:
                element.marker = normalize_block(element.marker) or None
        elif isinstance(element, Reference):
            element.text = normalize_block(element.text)
        elif isinstance(element, Table):
            element.headers = [normalize_block(h) for h in element.headers]
            element.rows = [[normalize_block(cell) for cell in row] for row in element.rows]
            if element.caption is not None:
                element.caption = normalize_block(element.caption) or None
        elif isinstance(element, ListBlock):
            element.items = [_normalize_list_item(item) for item in element.items]
        elif isinstance(element, Image) and element.caption is not None:
            element.caption = normalize_block(element.caption) or None


def _normalize_list_item(item: ListItem) -> ListItem:
    return ListItem(
        text=normalize_list_item(item.text),
        children=[_normalize_list_item(child) for child in item.children],
    )


class _Counter:
    """Monotonic reading-order counter (1-based)."""

    def __init__(self) -> None:
        self._value = 0

    def next(self) -> int:
        self._value += 1
        return self._value
