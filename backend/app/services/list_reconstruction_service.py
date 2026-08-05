"""ListReconstructionService — merge split list chunks (brief §6, §16)."""

from __future__ import annotations

from app.context.reconstruction import reconstruct_lists
from app.context.types import AssemblyDecision, EvidenceBlock


class ListReconstructionService:
    def reconstruct(
        self, blocks: list[EvidenceBlock], *, max_lists: int
    ) -> tuple[list[EvidenceBlock], int, list[AssemblyDecision]]:
        return reconstruct_lists(blocks, max_lists=max_lists)
