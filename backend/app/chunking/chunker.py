"""StructuralChunker — turns structural units into chunks (brief §2, §8, §9).

Boundaries come from structure. Token limits only decide when a *single*
structural unit is too big to stand alone, and even then the split happens at
the next natural boundary inward:

    prose unit   → split between paragraphs; only a single oversized paragraph
                   is ever split, and then only at sentence boundaries.
    table unit   → split between ROWS, repeating the header row. Never mid-row.
    list  unit   → split between TOP-LEVEL items. Nested children never orphaned.

Overlap (brief §9) is semantic, never a sliding window:
  1. heading inheritance — carried as metadata, see `PlannedChunk.contextualized_text`;
  2. a unit's introductory sentence is repeated on its continuation chunks;
  3. a rule is kept with the exception that qualifies it — and when they cannot
     fit together, the rule is repeated as the exception chunk's prefix
     (docs/05 §2.1: never state a rule as absolute when the source qualifies it).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.chunking.text import (
    element_text,
    extract_references,
    is_exception,
    is_rule,
    list_structure,
    render_list,
    render_table,
    split_sentences,
    table_structure,
)
from app.chunking.tokens import TokenEstimator
from app.chunking.types import ChunkUnit, PlannedChunk, SectionContext
from app.core.config import ChunkingSettings
from app.ingestion.normalized import Element, ListBlock, ListItem, Table
from app.models.enums import ChunkType

# An introductory sentence is only worth repeating if it is genuinely a lead-in.
_MAX_INTRO_CHARS = 200


@dataclass(slots=True)
class _Block:
    """A unit of prose text bound to the element it came from (for citations)."""

    text: str
    element: Element


class StructuralChunker:
    def __init__(self, settings: ChunkingSettings, estimator: TokenEstimator) -> None:
        self._settings = settings
        self._estimator = estimator

    def chunk(self, units: list[ChunkUnit]) -> list[PlannedChunk]:
        chunks: list[PlannedChunk] = []
        for unit in units:
            if unit.chunk_type is ChunkType.TABLE:
                chunks.extend(self._chunk_table(unit))
            elif unit.chunk_type is ChunkType.LIST:
                chunks.extend(self._chunk_list(unit))
            else:
                chunks.extend(self._chunk_prose(unit))
        return chunks

    # --- prose ---------------------------------------------------------------

    def _chunk_prose(self, unit: ChunkUnit) -> list[PlannedChunk]:
        blocks = [
            _Block(text=text, element=el)
            for el in unit.elements
            if (text := element_text(el).strip())
        ]
        if not blocks:
            return []

        groups = self._pack_blocks(blocks)
        groups = self._merge_tiny_tail(groups)
        intro = self._intro_sentence(blocks[0].text)

        chunks: list[PlannedChunk] = []
        for index, group in enumerate(groups):
            prefix = self._overlap_prefix(index, group, groups, intro)
            body = "\n\n".join(block.text for block in group)
            content = f"{prefix}\n\n{body}" if prefix else body
            # Overlap is context, not content: it must never push a chunk past
            # the hard ceiling the validator enforces. If it would, drop it —
            # the parent chunk and the parent-child link still carry the context.
            if prefix and self._tokens(content) > self._settings.max_tokens:
                content = body
            chunks.append(
                self._build(
                    unit.section,
                    self._prose_type(unit, body),
                    content,
                    elements=[block.element for block in group],
                )
            )
        return chunks

    def _pack_blocks(self, blocks: list[_Block]) -> list[list[_Block]]:
        groups: list[list[_Block]] = []
        current: list[_Block] = []
        index = 0
        while index < len(blocks):
            block = blocks[index]
            if self._tokens(block.text) > self._settings.max_tokens:
                # A single oversized paragraph: the only place we split on
                # sentences, and only after flushing what we already have.
                if current:
                    groups.append(current)
                    current = []
                groups.extend([piece] for piece in self._split_oversized(block))
                index += 1
                continue

            if not current:
                current = [block]
                index += 1
                continue

            candidate = current + [block]
            joined = self._tokens("\n\n".join(b.text for b in candidate))
            if joined <= self._settings.target_max_tokens:
                current = candidate
                index += 1
            elif (
                is_rule(current[-1].text)
                and is_exception(block.text)
                and joined <= self._settings.max_tokens
            ):
                # Cohesion: never end a chunk on a rule whose exception follows.
                current = candidate
                index += 1
            else:
                groups.append(current)
                current = []

        if current:
            groups.append(current)
        return groups

    def _split_oversized(self, block: _Block) -> list[_Block]:
        """Sentence-pack a single paragraph that exceeds the hard ceiling."""
        pieces: list[_Block] = []
        buffer: list[str] = []
        for sentence in split_sentences(block.text):
            candidate = " ".join([*buffer, sentence])
            if buffer and self._tokens(candidate) > self._settings.max_tokens:
                pieces.append(_Block(text=" ".join(buffer), element=block.element))
                buffer = [sentence]
            else:
                buffer.append(sentence)
        if buffer:
            pieces.append(_Block(text=" ".join(buffer), element=block.element))
        return pieces

    def _merge_tiny_tail(self, groups: list[list[_Block]]) -> list[list[_Block]]:
        """Fold a trailing sliver back into the previous chunk rather than let
        validation drop it (knowledge must not be lost to a size rule)."""
        if len(groups) < 2:
            return groups
        tail_chars = sum(len(b.text) for b in groups[-1])
        if tail_chars >= self._settings.min_chunk_chars:
            return groups
        merged = groups[-2] + groups[-1]
        if self._tokens("\n\n".join(b.text for b in merged)) > self._settings.max_tokens:
            return groups
        return [*groups[:-2], merged]

    def _overlap_prefix(
        self, index: int, group: list[_Block], groups: list[list[_Block]], intro: str | None
    ) -> str:
        if index == 0:
            return ""
        previous_last = groups[index - 1][-1].text
        if is_exception(group[0].text) and is_rule(previous_last):
            # Carry the parent rule forward with its exception (brief §9).
            return previous_last
        if self._settings.intro_overlap and intro and not group[0].text.startswith(intro):
            return intro
        return ""

    @staticmethod
    def _intro_sentence(first_block_text: str) -> str | None:
        sentences = split_sentences(first_block_text)
        if not sentences:
            return None
        intro = sentences[0]
        return intro if len(intro) <= _MAX_INTRO_CHARS else None

    @staticmethod
    def _prose_type(unit: ChunkUnit, body: str) -> ChunkType:
        if unit.chunk_type is ChunkType.HEADING:
            return ChunkType.HEADING
        from app.chunking.text import classify_text

        return classify_text(body, heading=unit.section.section_heading)

    # --- tables --------------------------------------------------------------

    def _chunk_table(self, unit: ChunkUnit) -> list[PlannedChunk]:
        table = unit.elements[0]
        assert isinstance(table, Table)  # noqa: S101 - planner guarantees this

        full = render_table(table)
        if self._tokens(full) <= self._settings.max_tokens or not table.rows:
            return [
                self._build(
                    unit.section,
                    ChunkType.TABLE,
                    full,
                    elements=[table],
                    structured=table_structure(table),
                )
            ]

        # Too large: split between rows, repeating the header in every chunk so
        # each table chunk is independently readable. A row is never split.
        chunks: list[PlannedChunk] = []
        buffer: list[list[str]] = []
        for row in table.rows:
            candidate = [*buffer, row]
            if buffer and self._tokens(self._render_rows(table, candidate)) > (
                self._settings.target_max_tokens
            ):
                chunks.append(self._table_slice(unit.section, table, buffer))
                buffer = [row]
            else:
                buffer = candidate
        if buffer:
            chunks.append(self._table_slice(unit.section, table, buffer))
        return chunks

    @staticmethod
    def _render_rows(table: Table, rows: list[list[str]]) -> str:
        lines: list[str] = []
        if table.caption:
            lines.append(table.caption)
        if table.headers:
            lines.append(" | ".join(table.headers))
        lines.extend(" | ".join(row) for row in rows)
        return "\n".join(lines)

    def _table_slice(
        self, section: SectionContext, table: Table, rows: list[list[str]]
    ) -> PlannedChunk:
        structure = table_structure(table)
        structure["rows"] = [list(row) for row in rows]
        structure["num_rows"] = len(rows) + (1 if table.headers else 0)
        return self._build(
            section,
            ChunkType.TABLE,
            self._render_rows(table, rows),
            elements=[table],
            structured=structure,
        )

    # --- lists ---------------------------------------------------------------

    def _chunk_list(self, unit: ChunkUnit) -> list[PlannedChunk]:
        block = unit.elements[0]
        assert isinstance(block, ListBlock)  # noqa: S101 - planner guarantees this

        full = render_list(block)
        if self._tokens(full) <= self._settings.max_tokens or not block.items:
            return [
                self._build(
                    unit.section,
                    ChunkType.LIST,
                    full,
                    elements=[block],
                    structured=list_structure(block),
                )
            ]

        # Split between top-level items; nested children travel with their parent.
        chunks: list[PlannedChunk] = []
        buffer: list[ListItem] = []
        for item in block.items:
            candidate = [*buffer, item]
            slice_block = block.model_copy(update={"items": candidate})
            if buffer and self._tokens(render_list(slice_block)) > self._settings.target_max_tokens:
                chunks.append(self._list_slice(unit.section, block, buffer))
                buffer = [item]
            else:
                buffer = candidate
        if buffer:
            chunks.append(self._list_slice(unit.section, block, buffer))
        return chunks

    def _list_slice(
        self, section: SectionContext, block: ListBlock, items: list[ListItem]
    ) -> PlannedChunk:
        slice_block = block.model_copy(update={"items": items})
        return self._build(
            section,
            ChunkType.LIST,
            render_list(slice_block),
            elements=[block],
            structured=list_structure(slice_block),
        )

    # --- shared --------------------------------------------------------------

    def _build(
        self,
        section: SectionContext,
        chunk_type: ChunkType,
        content: str,
        *,
        elements: list[Element],
        structured: dict | None = None,
    ) -> PlannedChunk:
        orders = [el.reading_order for el in elements]
        pages = [el.page_number for el in elements if el.page_number is not None]
        body = content.strip()
        return PlannedChunk(
            id=uuid.uuid4(),
            section=section,
            chunk_type=chunk_type,
            content=body,
            structured_content=structured,
            start_element=min(orders),
            end_element=max(orders),
            page_start=min(pages) if pages else None,
            page_end=max(pages) if pages else None,
            references_section=extract_references(body),
            token_estimate=self._tokens(body),
        )

    def _tokens(self, text: str) -> int:
        return self._estimator.estimate(text)
