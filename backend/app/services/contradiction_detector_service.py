"""ContradictionDetectorService — scans context blocks for conflicting policies or rules (Tier 4 & RAG Roadmap)."""

from __future__ import annotations

import re

from app.context.types import ContextPackage


class ContradictionReport:
    def __init__(
        self,
        detected: bool,
        message: str | None = None,
        conflicting_blocks: list[int] | None = None,
    ) -> None:
        self.detected = detected
        self.message = message
        self.conflicting_blocks = conflicting_blocks or []


class ContradictionDetectorService:
    def detect_contradictions(self, package: ContextPackage) -> ContradictionReport:
        for i, block_a in enumerate(package.blocks):
            for j, block_b in enumerate(package.blocks):
                if i >= j:
                    continue

                # Cross-document conflict scanning
                if block_a.citations[0].document_id != block_b.citations[0].document_id:
                    # 1. Attendance percentage discrepancy
                    if (
                        "attendance" in block_a.text.lower()
                        and "attendance" in block_b.text.lower()
                    ):
                        pct_a = set(re.findall(r"\b(\d+)%", block_a.text))
                        pct_b = set(re.findall(r"\b(\d+)%", block_b.text))
                        if pct_a and pct_b and pct_a != pct_b:
                            return ContradictionReport(
                                detected=True,
                                message="Conflicting information exists in the current university knowledge base.",
                                conflicting_blocks=[i + 1, j + 1],
                            )

                    # 2. Fee / refund discrepancy
                    if any(t in block_a.text.lower() for t in ["fee", "refund", "charge"]) and any(
                        t in block_b.text.lower() for t in ["fee", "refund", "charge"]
                    ):
                        nums_a = set(re.findall(r"\b\d+\b", block_a.text))
                        nums_b = set(re.findall(r"\b\d+\b", block_b.text))
                        if nums_a and nums_b and not (nums_a & nums_b):
                            return ContradictionReport(
                                detected=True,
                                message="Conflicting information exists in the current university knowledge base.",
                                conflicting_blocks=[i + 1, j + 1],
                            )

        return ContradictionReport(detected=False)
