"""OrderingService — deterministic context ordering (brief §10, §16)."""

from __future__ import annotations

from app.context.ordering import order_blocks
from app.context.types import AssemblyDecision, EvidenceBlock, OrderingStrategy


class OrderingService:
    def order(
        self, blocks: list[EvidenceBlock], strategy: OrderingStrategy
    ) -> tuple[list[EvidenceBlock], list[AssemblyDecision]]:
        return order_blocks(blocks, strategy)
