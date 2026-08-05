"""DeduplicationService — remove duplicate/overlapping blocks (brief §7, §16)."""

from __future__ import annotations

from app.context.dedup import deduplicate
from app.context.types import AssemblyDecision, EvidenceBlock


class DeduplicationService:
    def deduplicate(
        self, blocks: list[EvidenceBlock]
    ) -> tuple[list[EvidenceBlock], list[AssemblyDecision]]:
        return deduplicate(blocks)
