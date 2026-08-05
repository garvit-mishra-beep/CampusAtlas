"""CitationValidatorService — resolve `[n]` markers to package citations (brief §8, §15).

Citations come from the ContextPackage by index, so fabrication is impossible; the
only failure is an out-of-range marker. Named `CitationValidatorService` (brief
§15) — distinct from Phase 7's context-phase `CitationValidationService`.
"""

from __future__ import annotations

from app.context.types import Citation, ContextPackage
from app.generation.citations import resolve_citations


class CitationValidatorService:
    def resolve(self, text: str, package: ContextPackage) -> tuple[list[Citation], list[int]]:
        """Return (citations for valid markers, fabricated out-of-range markers)."""
        return resolve_citations(text, package)
