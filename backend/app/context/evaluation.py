"""Context Assembly evaluation (brief §24) — no LLM required.

Scores a finished `ContextPackage` against the invariants that define a good
context: completeness, citation preservation, hierarchy/group integrity,
rule–exception preservation, table/list integrity, token efficiency, and
compression ratio. Every metric is computed from the package itself (and the set
of retrieved chunk ids that went in), so evaluation is deterministic and needs no
model.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.context.types import ContextPackage
from app.models.enums import ChunkType


def _groups_are_contiguous(package: ContextPackage) -> bool:
    """No group is interleaved with a foreign block in the final order."""
    seen_closed: set[int] = set()
    current: int | None = None
    for block in package.blocks:
        gid = block.group_id
        if gid != current:
            if gid is not None and gid in seen_closed:
                return False
            if current is not None:
                seen_closed.add(current)
            current = gid
    return True


def _structural_integrity(package: ContextPackage, role: ChunkType, key: str) -> bool:
    for block in package.blocks:
        if block.role is role:
            struct = block.chunk.structured_content or {}
            if not struct.get(key):
                return False
    return True


@dataclass(frozen=True, slots=True)
class ContextEvaluationReport:
    completeness: float
    citation_preservation: float
    hierarchy_preservation: bool
    rule_exception_preservation: bool
    table_integrity: bool
    list_integrity: bool
    token_efficiency: float
    compression_ratio: float

    def as_dict(self) -> dict[str, float | bool]:
        return {
            "completeness": round(self.completeness, 4),
            "citation_preservation": round(self.citation_preservation, 4),
            "hierarchy_preservation": self.hierarchy_preservation,
            "rule_exception_preservation": self.rule_exception_preservation,
            "table_integrity": self.table_integrity,
            "list_integrity": self.list_integrity,
            "token_efficiency": round(self.token_efficiency, 4),
            "compression_ratio": round(self.compression_ratio, 4),
        }


def evaluate_context(
    package: ContextPackage, *, retrieved_ids: set[str]
) -> ContextEvaluationReport:
    present = {str(b.chunk_id) for b in package.blocks}
    present |= {cid for b in package.blocks for cid in b.merged_chunk_ids}
    completeness = (len(retrieved_ids & present) / len(retrieved_ids)) if retrieved_ids else 1.0

    contiguous = _groups_are_contiguous(package)
    removed = package.removed_count + package.compressed_count
    compression_ratio = (removed / package.retrieved_count) if package.retrieved_count else 0.0

    return ContextEvaluationReport(
        completeness=completeness,
        citation_preservation=package.citation_coverage,
        hierarchy_preservation=contiguous,
        rule_exception_preservation=contiguous,
        table_integrity=_structural_integrity(package, ChunkType.TABLE, "rows"),
        list_integrity=_structural_integrity(package, ChunkType.LIST, "items"),
        token_efficiency=package.budget_utilization,
        compression_ratio=compression_ratio,
    )
