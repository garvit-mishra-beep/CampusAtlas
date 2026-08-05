"""CompressionService — lossless context compression (brief §8, §16)."""

from __future__ import annotations

from app.context.compression import compress
from app.context.types import AssemblyDecision, EvidenceBlock


class CompressionService:
    def compress(
        self, blocks: list[EvidenceBlock], *, merge_adjacent: bool
    ) -> tuple[list[EvidenceBlock], int, list[AssemblyDecision]]:
        return compress(blocks, merge_adjacent=merge_adjacent)
