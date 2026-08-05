"""Context ordering (brief §10).

Orders the surviving evidence so the package reads naturally, while keeping every
group (rule/exception, reconstructed structure) contiguous. Two strategies:

* **rerank** (default) — groups ordered by their best cross-encoder rank, so the
  most relevant evidence leads; within a group, document order.
* **document** — groups ordered by document then section, for a source-faithful
  read.

Deterministic: every sort key ends in the chunk id, so ties never reorder by
accident (brief: Deterministic Assembly).
"""

from __future__ import annotations

from app.context.types import AssemblyDecision, EvidenceBlock, OrderingStrategy


def partition_groups(blocks: list[EvidenceBlock]) -> list[list[EvidenceBlock]]:
    """Partition blocks into groups (shared group_id) / singletons, first-seen order."""
    groups: dict[object, list[EvidenceBlock]] = {}
    order: list[object] = []
    for block in blocks:
        key: object = (
            ("g", block.group_id) if block.group_id is not None else ("s", str(block.chunk_id))
        )
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(block)
    return [groups[key] for key in order]


def order_blocks(
    blocks: list[EvidenceBlock], strategy: OrderingStrategy
) -> tuple[list[EvidenceBlock], list[AssemblyDecision]]:
    groups = partition_groups(blocks)
    for group in groups:
        group.sort(key=lambda b: (str(b.chunk.document_version_id), b.chunk.chunk_index))

    if strategy is OrderingStrategy.DOCUMENT:
        groups.sort(
            key=lambda g: (
                str(g[0].chunk.document_id),
                str(g[0].chunk.document_version_id),
                g[0].chunk.chunk_index,
                str(g[0].chunk_id),
            )
        )
    else:  # RERANK
        groups.sort(
            key=lambda g: (
                min(b.rerank_rank for b in g),
                str(g[0].chunk.document_id),
                g[0].chunk.chunk_index,
                str(g[0].chunk_id),
            )
        )

    ordered = [block for group in groups for block in group]
    decisions = [
        AssemblyDecision(
            stage="ordering",
            action=strategy.value,
            detail=f"ordered {len(groups)} group(s) by {strategy.value}",
        )
    ]
    return ordered, decisions
