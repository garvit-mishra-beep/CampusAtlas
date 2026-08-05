"""TableReconstructionService — merge split table chunks (brief §5, §16)."""

from __future__ import annotations

from app.context.reconstruction import reconstruct_tables
from app.context.types import AssemblyDecision, EvidenceBlock


class TableReconstructionService:
    def reconstruct(
        self, blocks: list[EvidenceBlock], *, max_tables: int
    ) -> tuple[list[EvidenceBlock], int, list[AssemblyDecision]]:
        return reconstruct_tables(blocks, max_tables=max_tables)
