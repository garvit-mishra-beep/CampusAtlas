"""Rule–exception preservation (brief §4) — the mandatory invariant.

A rule and the exception that qualifies it must never be separated (docs/05 §2.1:
never state a rule as absolute when the source qualifies it). The chunker already
co-locates them where it can; this stage handles the case where they arrive as
*separate* blocks: it assigns the same `group_id` to the RULE / EXCEPTION /
DEFINITION blocks of one section, so downstream dedup, budgeting, and ordering
keep them together and drop them together.

Grouping key is `(document_version_id, section_path)`, restricted to
rule-shaped types, and only formed when an EXCEPTION is present (a lone rule or a
lone definition needs no protection). Footnotes are folded into prose at ingest
(there is no FOOTNOTE chunk type), so they travel with their paragraph already.

Pure: mutates only `group_id` on the passed blocks and returns the decisions.
"""

from __future__ import annotations

from collections import defaultdict

from app.context.types import AssemblyDecision, EvidenceBlock
from app.models.enums import ChunkType

_GROUPED_TYPES = {ChunkType.RULE, ChunkType.EXCEPTION, ChunkType.DEFINITION}


def group_rule_exceptions(blocks: list[EvidenceBlock]) -> list[AssemblyDecision]:
    buckets: dict[tuple[str, str], list[EvidenceBlock]] = defaultdict(list)
    for block in blocks:
        if block.role in _GROUPED_TYPES:
            key = (str(block.chunk.document_version_id), block.chunk.section_path)
            buckets[key].append(block)

    decisions: list[AssemblyDecision] = []
    next_group = _max_existing_group(blocks) + 1
    for members in buckets.values():
        types = {m.role for m in members}
        if len(members) < 2 or ChunkType.EXCEPTION not in types:
            continue
        for member in members:
            member.group_id = next_group
        decisions.append(
            AssemblyDecision(
                stage="rule_exception",
                action="grouped",
                detail=(
                    f"kept {len(members)} rule/exception/definition blocks together "
                    f"(group {next_group})"
                ),
            )
        )
        next_group += 1
    return decisions


def _max_existing_group(blocks: list[EvidenceBlock]) -> int:
    groups = [b.group_id for b in blocks if b.group_id is not None]
    return max(groups) if groups else -1
