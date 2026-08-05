"""ChunkPlanner — decides WHERE the structural boundaries are (brief §1, §2).

Walks the `NormalizedDocument` section tree depth-first and emits `ChunkUnit`s:
atomic structural units that must never be split across a structural boundary.
A table is a unit. A list is a unit. A run of consecutive prose is a unit.

The planner makes no size decisions — that is the chunker's job. This separation
is what keeps "structure first, tokens second" honest: a token budget can never
cause the planner to merge a table into a paragraph.
"""

from __future__ import annotations

from app.chunking.text import classify_text, element_text
from app.chunking.types import ChunkUnit, SectionContext
from app.ingestion.normalized import (
    Element,
    Heading,
    Image,
    ListBlock,
    NormalizedDocument,
    Section,
    Table,
)
from app.models.enums import ChunkType


class ChunkPlanner:
    def plan(self, document: NormalizedDocument) -> list[ChunkUnit]:
        units: list[ChunkUnit] = []
        for section in document.sections:
            self._plan_section(section, ancestors=(), parent_path=None, units=units)
        return units

    def _plan_section(
        self,
        section: Section,
        *,
        ancestors: tuple[str, ...],
        parent_path: str | None,
        units: list[ChunkUnit],
    ) -> None:
        # Heading inheritance (brief §3): the ancestor chain plus this heading.
        heading_path = ancestors + ((section.heading_text,) if section.heading_text else ())
        context = SectionContext(
            section_path=section.section_path,
            section_heading=section.heading_text,
            parent_section=parent_path,
            heading_path=heading_path,
        )

        units.extend(self._plan_elements(section.elements, context))

        for subsection in section.subsections:
            self._plan_section(
                subsection,
                ancestors=heading_path,
                parent_path=section.section_path,
                units=units,
            )

    def _plan_elements(self, elements: list[Element], context: SectionContext) -> list[ChunkUnit]:
        units: list[ChunkUnit] = []
        prose: list[Element] = []

        def flush_prose() -> None:
            if prose:
                units.append(self._prose_unit(list(prose), context))
                prose.clear()

        for element in elements:
            if isinstance(element, Table):
                flush_prose()
                units.append(
                    ChunkUnit(section=context, chunk_type=ChunkType.TABLE, elements=[element])
                )
            elif isinstance(element, ListBlock):
                flush_prose()
                units.append(
                    ChunkUnit(section=context, chunk_type=ChunkType.LIST, elements=[element])
                )
            elif isinstance(element, Image):
                # Images carry no text — they are citation context, not knowledge
                # (Phase 3B stores metadata only). Never a chunk.
                continue
            else:
                prose.append(element)

        flush_prose()
        return units

    @staticmethod
    def _prose_unit(elements: list[Element], context: SectionContext) -> ChunkUnit:
        if all(isinstance(el, Heading) for el in elements):
            chunk_type = ChunkType.HEADING
        else:
            text = "\n\n".join(filter(None, (element_text(el) for el in elements)))
            chunk_type = classify_text(text, heading=context.section_heading)
        return ChunkUnit(section=context, chunk_type=chunk_type, elements=elements)
