"""Token budget management (brief §9).

Fits the evidence into the token budget without ever splitting a group (a
rule/exception pair or a reconstructed table is kept whole or dropped whole) and
without truncating blindly (brief §9, rule #8):

* Groups are prioritised retrieved-first, then by best cross-encoder rank.
* Whole groups are admitted greedily while they fit.
* If the single most-critical group alone exceeds the budget, it is kept anyway
  (marked over-budget) rather than returning empty context — never drop the most
  relevant evidence to satisfy a soft budget (documented deviation, ADR-009).

Returns kept blocks in priority order (the ordering stage arranges reading order).
Pure.
"""

from __future__ import annotations

from app.context.ordering import partition_groups
from app.context.types import AssemblyDecision, BlockOrigin, EvidenceBlock


def fit_budget(
    blocks: list[EvidenceBlock], *, budget: int
) -> tuple[list[EvidenceBlock], list[EvidenceBlock], int, bool, list[AssemblyDecision]]:
    groups = partition_groups(blocks)

    def priority(group: list[EvidenceBlock]) -> tuple[int, int, str]:
        retrieved = 0 if any(b.origin is BlockOrigin.RETRIEVED for b in group) else 1
        return (retrieved, min(b.rerank_rank for b in group), str(group[0].chunk_id))

    groups.sort(key=priority)

    kept: list[EvidenceBlock] = []
    dropped: list[EvidenceBlock] = []
    total = 0
    over_budget = False
    decisions: list[AssemblyDecision] = []

    for group in groups:
        group_tokens = sum(b.token_count for b in group)
        if not kept and total + group_tokens > budget:
            # Most-critical group exceeds budget alone → keep it, flag over-budget.
            kept.extend(group)
            total += group_tokens
            over_budget = True
            decisions.append(
                AssemblyDecision(
                    stage="budget",
                    action="kept_over_budget",
                    detail=f"top group ({group_tokens}t) exceeds budget ({budget}t); kept",
                    chunk_id=str(group[0].chunk_id),
                )
            )
        elif total + group_tokens <= budget:
            kept.extend(group)
            total += group_tokens
        else:
            dropped.extend(group)
            decisions.append(
                AssemblyDecision(
                    stage="budget",
                    action="dropped_over_budget",
                    detail=f"group ({group_tokens}t) would exceed budget ({budget}t)",
                    chunk_id=str(group[0].chunk_id),
                )
            )
    return kept, dropped, total, over_budget, decisions
