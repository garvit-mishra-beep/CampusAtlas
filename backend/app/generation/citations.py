"""Citation resolution (brief §8, §9) — pure.

Citations are **resolved from the ContextPackage by block index**, never parsed
out of the LLM's free text. The model emits `[n]` markers; each is mapped to
`package.blocks[n-1]`'s citation(s). This makes citation *fabrication structurally
impossible* (Citation Accuracy 100% by construction, rule #4): the only failure
mode is an **out-of-range** marker, which is reported as fabricated so the
response validator can reject it.
"""

from __future__ import annotations

import re

from app.context.types import Citation, ContextPackage

_MARKER_RE = re.compile(r"\[(\d+)\]")


def parse_markers(text: str) -> list[int]:
    """Distinct block indices referenced, in first-seen order."""
    seen: dict[int, None] = {}
    for match in _MARKER_RE.findall(text):
        seen.setdefault(int(match), None)
    return list(seen)


def resolve_citations(text: str, package: ContextPackage) -> tuple[list[Citation], list[int]]:
    """Return (citations for valid markers, fabricated out-of-range markers)."""
    citations: list[Citation] = []
    fabricated: list[int] = []
    seen_chunks: set[str] = set()
    for index in parse_markers(text):
        if 1 <= index <= len(package.blocks):
            for citation in package.blocks[index - 1].citations:
                if citation.chunk_id not in seen_chunks:
                    seen_chunks.add(citation.chunk_id)
                    citations.append(citation)
        else:
            fabricated.append(index)
    return citations, fabricated
