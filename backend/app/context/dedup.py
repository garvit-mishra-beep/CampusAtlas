"""Context deduplication (brief §7).

Removes redundancy introduced by expansion (a parent/child loaded that duplicates
a retrieved chunk) and by overlap prefixes:

* **Exact duplicates** — identical `content_hash`; keep the better-ranked copy.
* **Strict containment** — a block whose text is wholly inside a kept block's
  text; the fuller block already carries it, so the fragment is redundant.

Guardrails so supporting evidence is never lost (brief §7): grouped blocks
(rule/exception) are never removed by containment, and a retrieved block is never
removed in favour of an expanded one. Pure.
"""

from __future__ import annotations

from app.context.types import AssemblyDecision, BlockOrigin, EvidenceBlock


def deduplicate(
    blocks: list[EvidenceBlock],
) -> tuple[list[EvidenceBlock], list[AssemblyDecision]]:
    decisions: list[AssemblyDecision] = []

    # 1. exact-duplicate removal (keep the better-ranked / first-seen copy).
    by_hash: dict[str, EvidenceBlock] = {}
    deduped: list[EvidenceBlock] = []
    for block in blocks:
        digest = block.chunk.content_hash
        existing = by_hash.get(digest)
        if existing is not None:
            decisions.append(
                AssemblyDecision(
                    stage="dedup",
                    action="removed_duplicate",
                    detail=f"identical to chunk {existing.chunk.id}",
                    chunk_id=str(block.chunk.id),
                )
            )
            continue
        by_hash[digest] = block
        deduped.append(block)

    # 2. strict-containment removal (never break a group; keep retrieved over expanded).
    final: list[EvidenceBlock] = []
    for block in deduped:
        if block.group_id is None and _is_contained(block, deduped):
            decisions.append(
                AssemblyDecision(
                    stage="dedup",
                    action="removed_overlap",
                    detail="text is fully contained in another block",
                    chunk_id=str(block.chunk.id),
                )
            )
            continue
        final.append(block)
    return final, decisions


def _is_contained(block: EvidenceBlock, others: list[EvidenceBlock]) -> bool:
    text = block.text
    for other in others:
        if other is block:
            continue
        if len(other.text) <= len(text):
            continue
        if text and text in other.text:
            # Don't let an expanded block evict the retrieved evidence it contains.
            if block.origin is BlockOrigin.RETRIEVED and other.is_expanded:
                continue
            return True
    return False
