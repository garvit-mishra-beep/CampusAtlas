"""Text helpers for chunking: element rendering, classification, references.

Pure functions — no I/O, no state. Classification is heuristic metadata used to
route retrieval strategies later (brief §5) and, critically, to keep a rule
attached to the exception that qualifies it (docs/05 §2.1).
"""

from __future__ import annotations

import re

from app.ingestion.normalized import (
    Element,
    Footnote,
    Heading,
    ListBlock,
    ListItem,
    Paragraph,
    Reference,
    Table,
)
from app.models.enums import ChunkType

# --- classification patterns ------------------------------------------------
# Ordered by specificity: an "except..." sentence that also contains "shall" is
# an EXCEPTION, not a RULE.
_EXCEPTION_RE = re.compile(
    r"\b(except|exception|exempt|provided that|notwithstanding|unless)\b", re.IGNORECASE
)
_DEFINITION_RE = re.compile(
    r"\b(means|shall mean|is defined as|refers to|for the purposes of this)\b", re.IGNORECASE
)
_RULE_RE = re.compile(r"\b(shall|must|is required to|are required to|may not)\b", re.IGNORECASE)
_NOTICE_RE = re.compile(r"\b(notice|circular|notification|hereby informed)\b", re.IGNORECASE)
_APPENDIX_RE = re.compile(r"^\s*(appendix|annexure|annex|schedule)\b", re.IGNORECASE)

# "as defined in Section 4.1", "see Clause 2", "Regulation 7.3"
_REFERENCE_RE = re.compile(
    r"\b(?:section|clause|regulation|rule|article|paragraph|para)\s+" r"(\d+(?:\.\d+)*)",
    re.IGNORECASE,
)

# Sentence boundary: end punctuation followed by whitespace. Conservative — it
# will not split on "No." or decimals because a digit/lowercase must not follow.
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"'])")


def element_text(element: Element) -> str:
    """The verbatim text an element contributes to a prose chunk."""
    if isinstance(element, Paragraph | Heading | Footnote | Reference):
        return element.text
    return ""


def render_table(table: Table) -> str:
    """A faithful textual rendering of a table for embedding.

    The table's real structure is preserved separately in
    `PlannedChunk.structured_content` — this string is the *view*, not the
    storage, so nothing is flattened away (brief §6).
    """
    lines: list[str] = []
    if table.caption:
        lines.append(table.caption)
    if table.headers:
        lines.append(" | ".join(table.headers))
    lines.extend(" | ".join(row) for row in table.rows)
    return "\n".join(lines)


def render_list(block: ListBlock) -> str:
    """Render a list preserving ordering and nesting (brief §7)."""

    lines: list[str] = []

    def walk(items: list[ListItem], depth: int) -> None:
        for index, item in enumerate(items, start=1):
            marker = f"{index}." if block.ordered else "-"
            lines.append(f"{'  ' * depth}{marker} {item.text}")
            walk(item.children, depth + 1)

    walk(block.items, 0)
    return "\n".join(lines)


def table_structure(table: Table) -> dict:
    return {
        "type": "table",
        "caption": table.caption,
        "headers": list(table.headers),
        "rows": [list(row) for row in table.rows],
        "num_rows": table.num_rows,
        "num_cols": table.num_cols,
    }


def list_structure(block: ListBlock) -> dict:
    def dump(items: list[ListItem]) -> list[dict]:
        return [{"text": i.text, "children": dump(i.children)} for i in items]

    return {"type": "list", "ordered": block.ordered, "items": dump(block.items)}


def classify_text(text: str, *, heading: str | None = None) -> ChunkType:
    """Classify a prose chunk. Never fails: falls back to PARAGRAPH."""

    if heading and _APPENDIX_RE.search(heading):
        return ChunkType.APPENDIX
    if _EXCEPTION_RE.search(text):
        return ChunkType.EXCEPTION
    if _DEFINITION_RE.search(text):
        return ChunkType.DEFINITION
    if _RULE_RE.search(text):
        return ChunkType.RULE
    if _NOTICE_RE.search(text) or (heading and _NOTICE_RE.search(heading)):
        return ChunkType.NOTICE
    return ChunkType.PARAGRAPH


def is_exception(text: str) -> bool:
    return bool(_EXCEPTION_RE.search(text))


def is_rule(text: str) -> bool:
    return bool(_RULE_RE.search(text)) and not is_exception(text)


def extract_references(text: str) -> list[str]:
    """Section paths this chunk explicitly references (docs/04 `references_section`)."""
    seen: dict[str, None] = {}
    for match in _REFERENCE_RE.finditer(text):
        seen.setdefault(match.group(1), None)
    return list(seen)


def split_sentences(text: str) -> list[str]:
    """Split into sentences. Only used as the last resort, when a single
    paragraph exceeds the hard token ceiling (brief §8)."""
    parts = [part.strip() for part in _SENTENCE_RE.split(text) if part.strip()]
    return parts or ([text] if text else [])
