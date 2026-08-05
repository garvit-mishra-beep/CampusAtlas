"""ParentExpansionService — intelligent context expansion (brief §3, §16).

When only a narrow clause (e.g. an exception) was retrieved, the answer often
needs its parent (the heading/rule it qualifies) — and sometimes its children.
This service walks the parent–child graph outward from the validated evidence and
pulls in the neighbouring chunks, **governance-filtered** (a parent from a
superseded version is never added, rule #5), deduplicated against what is already
present, and capped by configurable depth and count so context never explodes.

Expanded chunks inherit the rerank rank of the chunk they were expanded from
(they sit near their anchor) but carry no cross-encoder score, and are marked
`EXPANDED_PARENT` / `EXPANDED_CHILD` — so budgeting always prefers retrieved
evidence over expansion.
"""

from __future__ import annotations

import uuid

from app.context.types import AssemblyDecision, BlockOrigin, ValidatedEvidence
from app.core.logging import get_logger
from app.repositories.assembly import AssemblyRepository
from app.retrieval.types import RetrievalFilterSpec

_logger = get_logger(__name__)


class ParentExpansionService:
    def __init__(self, repository: AssemblyRepository) -> None:
        self._repo = repository

    async def expand(
        self,
        evidence: list[ValidatedEvidence],
        *,
        spec: RetrievalFilterSpec,
        expansion_depth: int,
        max_parents: int,
        max_children: int,
    ) -> tuple[list[ValidatedEvidence], list[AssemblyDecision]]:
        present: dict[uuid.UUID, int] = {e.chunk.id: e.rerank_rank for e in evidence}
        added: list[ValidatedEvidence] = []
        decisions: list[AssemblyDecision] = []

        if max_parents > 0:
            await self._expand_parents(
                present, added, decisions, spec, expansion_depth, max_parents
            )
        if max_children > 0:
            await self._expand_children(
                present, added, decisions, spec, expansion_depth, max_children
            )
        return added, decisions

    async def _expand_parents(
        self,
        present: dict[uuid.UUID, int],
        added: list[ValidatedEvidence],
        decisions: list[AssemblyDecision],
        spec: RetrievalFilterSpec,
        depth: int,
        cap: int,
    ) -> None:
        frontier = list(present.keys())
        for _ in range(max(1, depth)):
            if len(added) >= cap or not frontier:
                break
            parent_edges = await self._repo.load_parent_ids(frontier)
            wanted = [pid for pid in set(parent_edges.values()) if pid not in present]
            if not wanted:
                break
            parents = await self._repo.load_by_ids(wanted, spec)
            next_frontier: list[uuid.UUID] = []
            for child_id, parent_id in parent_edges.items():
                if len(added) >= cap:
                    break
                parent = parents.get(parent_id)
                if parent is None or parent.id in present:
                    continue
                rank = present.get(child_id, 0)
                present[parent.id] = rank
                added.append(
                    ValidatedEvidence(
                        chunk=parent,
                        rerank_rank=rank,
                        cross_encoder_score=0.0,
                        origin=BlockOrigin.EXPANDED_PARENT,
                    )
                )
                next_frontier.append(parent.id)
                decisions.append(
                    AssemblyDecision(
                        stage="expansion",
                        action="expanded_parent",
                        detail=f"added parent of chunk {child_id}",
                        chunk_id=str(parent.id),
                    )
                )
            frontier = next_frontier

    async def _expand_children(
        self,
        present: dict[uuid.UUID, int],
        added: list[ValidatedEvidence],
        decisions: list[AssemblyDecision],
        spec: RetrievalFilterSpec,
        depth: int,
        cap: int,
    ) -> None:
        frontier = list(present.keys())
        for _ in range(max(1, depth)):
            if len(added) >= cap or not frontier:
                break
            children_map = await self._repo.load_children(frontier, spec)
            next_frontier = []
            for parent_id, children in children_map.items():
                for child in children:
                    if len(added) >= cap:
                        break
                    if child.id in present:
                        continue
                    rank = present.get(parent_id, 0)
                    present[child.id] = rank
                    added.append(
                        ValidatedEvidence(
                            chunk=child,
                            rerank_rank=rank,
                            cross_encoder_score=0.0,
                            origin=BlockOrigin.EXPANDED_CHILD,
                        )
                    )
                    next_frontier.append(child.id)
                    decisions.append(
                        AssemblyDecision(
                            stage="expansion",
                            action="expanded_child",
                            detail=f"added child of chunk {parent_id}",
                            chunk_id=str(child.id),
                        )
                    )
            frontier = next_frontier
