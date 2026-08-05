"""ChunkPlanningService — structural boundary discovery (brief §15).

A thin business-layer seam over `ChunkPlanner`. Kept separate so the *policy*
(which planner, configured how) lives in services while the *algorithm* lives in
`app.chunking`, and so a future planner (e.g. clause-number aware) is a
constructor change here and nowhere else.
"""

from __future__ import annotations

from app.chunking.planner import ChunkPlanner
from app.chunking.types import ChunkUnit
from app.ingestion.normalized import NormalizedDocument


class ChunkPlanningService:
    def __init__(self, planner: ChunkPlanner | None = None) -> None:
        self._planner = planner or ChunkPlanner()

    def plan(self, document: NormalizedDocument) -> list[ChunkUnit]:
        return self._planner.plan(document)
