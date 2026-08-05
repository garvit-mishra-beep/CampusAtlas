"""The `NormalizedDocument` — CampusAtlas's stable internal document format.

This is the single most important artifact of Phase 3B. Everything downstream
(chunking, embeddings, retrieval) consumes THIS, never Docling output directly.
If Docling is ever replaced, only the parser adapter changes; this contract —
and the chunker/embedder/retriever built on it — stays put.

Design goals:
  * Preserve structure, never flatten (brief §6): a recursive `Section` tree.
  * Preserve reading order (brief §10): every element carries `reading_order`.
  * Preserve page mapping (brief §9): every element carries `page_number` and an
    optional bounding box, so future citations can point at a location.
  * Tables stay tabular (brief §7); lists keep their nesting (brief §8); images
    are metadata-only (brief §12).
  * Metadata lives apart from body text (brief §5): `DocumentMetadata`.

The model is a Pydantic v2 tree so it serializes losslessly to/from the JSONB
columns of `document_structures` (app.models.document_structure).
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

# Bump when the structure of this model changes incompatibly, so a stored
# structure can be identified (and, later, re-parsed) against the schema that
# produced it. Persisted on `document_structures.schema_version`.
NORMALIZED_SCHEMA_VERSION = 1


class ElementType(StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST = "list"
    TABLE = "table"
    IMAGE = "image"
    FOOTNOTE = "footnote"
    REFERENCE = "reference"


class BoundingBox(BaseModel):
    """Position of an element on its page (top-left origin, page coordinates).

    Optional everywhere — not every parser/element exposes geometry, and its
    absence must never break the pipeline.
    """

    model_config = ConfigDict(extra="forbid")

    left: float
    top: float
    right: float
    bottom: float


class _ElementBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # 1-based page this element belongs to; None if the parser can't attribute it.
    page_number: int | None = None
    # Monotonic position in the document's correct reading order (brief §10).
    reading_order: int
    bbox: BoundingBox | None = None


class Heading(_ElementBase):
    type: Literal[ElementType.HEADING] = ElementType.HEADING
    text: str
    level: int  # 1 = top-most (chapter), increasing = deeper


class Paragraph(_ElementBase):
    type: Literal[ElementType.PARAGRAPH] = ElementType.PARAGRAPH
    text: str


class ListItem(BaseModel):
    """One item in a list; `children` preserves nesting (brief §8)."""

    model_config = ConfigDict(extra="forbid")

    text: str
    children: list[ListItem] = Field(default_factory=list)


class ListBlock(_ElementBase):
    type: Literal[ElementType.LIST] = ElementType.LIST
    ordered: bool
    items: list[ListItem] = Field(default_factory=list)


class Table(_ElementBase):
    """A table kept tabular, never flattened to text (brief §7)."""

    type: Literal[ElementType.TABLE] = ElementType.TABLE
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    num_rows: int = 0
    num_cols: int = 0
    caption: str | None = None


class Image(_ElementBase):
    """Image METADATA only — never the pixels (brief §12)."""

    type: Literal[ElementType.IMAGE] = ElementType.IMAGE
    caption: str | None = None


class Footnote(_ElementBase):
    type: Literal[ElementType.FOOTNOTE] = ElementType.FOOTNOTE
    text: str
    marker: str | None = None


class Reference(_ElementBase):
    type: Literal[ElementType.REFERENCE] = ElementType.REFERENCE
    text: str


# Discriminated union — the `type` field selects the concrete element on load.
Element = Annotated[
    Heading | Paragraph | ListBlock | Table | Image | Footnote | Reference,
    Field(discriminator="type"),
]


class Section(BaseModel):
    """A structural node: an optional heading, its direct content elements, and
    nested subsections. The recursion is what preserves hierarchy (brief §6).

    `section_path` is a dotted positional path (e.g. "2.1.3") assigned during
    normalization; it and `heading_text` are exactly what the future `chunks`
    table needs (docs/04 §1.3: `section_path`, `section_heading`).
    """

    model_config = ConfigDict(extra="forbid")

    section_path: str
    heading_text: str | None = None
    level: int
    elements: list[Element] = Field(default_factory=list)
    subsections: list[Section] = Field(default_factory=list)


class DocumentMetadata(BaseModel):
    """Document-level metadata, stored apart from body text (brief §5).

    Every field is optional: parsers surface different subsets, and a missing
    value must degrade gracefully rather than fail the parse.
    """

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    author: str | None = None
    department: str | None = None
    institution: str | None = None
    language: str | None = None
    creation_date: datetime | None = None
    modified_date: datetime | None = None
    page_count: int | None = None
    document_type: str | None = None


class PageInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page_number: int
    width: float | None = None
    height: float | None = None


class NormalizedDocument(BaseModel):
    """The complete normalized representation of one document version."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = NORMALIZED_SCHEMA_VERSION
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    pages: list[PageInfo] = Field(default_factory=list)
    sections: list[Section] = Field(default_factory=list)
    # Provenance: which parser produced this, and did it need OCR (brief §11).
    parser_name: str = ""
    parser_version: str = ""
    ocr_used: bool = False

    # --- derived counts (used for metrics/logging & quality gates) -----------

    def iter_sections(self) -> list[Section]:
        """Depth-first flatten of the section tree (reading order preserved)."""
        out: list[Section] = []

        def walk(nodes: list[Section]) -> None:
            for node in nodes:
                out.append(node)
                walk(node.subsections)

        walk(self.sections)
        return out

    def iter_elements(self) -> list[Element]:
        return [el for section in self.iter_sections() for el in section.elements]

    def count_of(self, element_type: ElementType) -> int:
        return sum(1 for el in self.iter_elements() if el.type is element_type)

    @property
    def page_count(self) -> int:
        return len(self.pages)

    @property
    def section_count(self) -> int:
        return len(self.iter_sections())

    @property
    def table_count(self) -> int:
        return self.count_of(ElementType.TABLE)

    @property
    def heading_count(self) -> int:
        # Headings live on Section nodes, not as elements; count sections that
        # carry a heading, plus any inline Heading elements.
        section_headings = sum(1 for s in self.iter_sections() if s.heading_text)
        inline = self.count_of(ElementType.HEADING)
        return section_headings + inline

    @property
    def paragraph_count(self) -> int:
        return self.count_of(ElementType.PARAGRAPH)

    def text_length(self) -> int:
        """Total characters of body text — the quality gate for "almost no
        text" documents (brief §14)."""
        total = 0
        for el in self.iter_elements():
            if isinstance(el, Paragraph | Heading | Footnote | Reference):
                total += len(el.text)
            elif isinstance(el, Table):
                total += sum(len(c) for row in el.rows for c in row)
                total += sum(len(h) for h in el.headers)
            elif isinstance(el, ListBlock):
                total += _list_text_length(el.items)
        for section in self.iter_sections():
            if section.heading_text:
                total += len(section.heading_text)
        return total


def _list_text_length(items: list[ListItem]) -> int:
    return sum(len(item.text) + _list_text_length(item.children) for item in items)


# Pydantic needs the forward reference in ListItem/Section resolved.
ListItem.model_rebuild()
Section.model_rebuild()
