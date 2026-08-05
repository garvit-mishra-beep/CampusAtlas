"""CitationValidationService — every block keeps a complete citation (brief §11, §16).

The last integrity gate before the package ships: if any surviving block has lost
a citation identifier (document, version, or section), assembly fails closed with
`CitationIntegrityError` (rule #4) rather than emitting evidence that cannot be
cited. Reports the per-block coverage for the trace.
"""

from __future__ import annotations

from app.context.errors import CitationIntegrityError
from app.context.types import AssemblyDecision, EvidenceBlock


class CitationValidationService:
    def validate(self, blocks: list[EvidenceBlock]) -> list[AssemblyDecision]:
        decisions: list[AssemblyDecision] = []
        for block in blocks:
            if not block.citation.is_complete():
                raise CitationIntegrityError(
                    f"block {block.chunk_id} lost citation metadata during assembly"
                )
            decisions.append(
                AssemblyDecision(
                    stage="citation",
                    action="validated",
                    detail=f"{len(block.citations)} citation(s) intact",
                    chunk_id=str(block.chunk_id),
                )
            )
        return decisions
