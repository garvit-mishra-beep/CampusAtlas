"""RetrievalPlannerService — plans retrieval settings based on query intent and temporal details."""

from __future__ import annotations

import re
from typing import Any
from app.services.entity_extractor_service import EntityExtractorService, ExtractedEntities


class RetrievalIntent:
    ADMINISTRATIVE = "administrative"
    DEFINITION = "definition"
    COMPARISON = "comparison"
    TIMELINE = "timeline"
    EXCEPTION = "exception"
    COMPLEX_MULTI = "complex_multi"
    STANDARD = "standard"


class RetrievalPlan:
    def __init__(
        self,
        intent: str,
        chunk_limit: int,
        use_multi_step: bool,
        dense_weight: float = 0.5,
        sparse_weight: float = 0.5,
        retrieval_rounds: int = 1,
        rerank_candidate_count: int = 10,
        graph_expansion_enabled: bool = False,
        temporal_range: list[str] | None = None,
        threshold_override: float | None = None,
        context_token_budget: int = 2000,
        expansion_strategy: dict[str, Any] | None = None,
        planner_confidence: float = 0.8,
        entities: ExtractedEntities | None = None,
    ) -> None:
        self.intent = intent
        self.chunk_limit = chunk_limit
        self.use_multi_step = use_multi_step
        self.dense_weight = dense_weight
        self.sparse_weight = sparse_weight
        self.retrieval_rounds = retrieval_rounds
        self.rerank_candidate_count = rerank_candidate_count
        self.graph_expansion_enabled = graph_expansion_enabled
        self.temporal_range = temporal_range or []
        self.threshold_override = threshold_override
        self.context_token_budget = context_token_budget
        self.expansion_strategy = expansion_strategy or {"depth": 1, "max_parents": 1, "max_children": 1}
        self.planner_confidence = planner_confidence
        self.entities = entities or ExtractedEntities()


class RetrievalPlannerService:
    def __init__(self) -> None:
        self._extractor = EntityExtractorService()

    def plan(self, query: str) -> RetrievalPlan:
        q_lower = query.lower().strip()
        entities = self._extractor.extract(query)

        # Parse temporal dates
        years = re.findall(r"\b(20\d{2})\b", query)
        if entities.temporal and entities.temporal not in years and not entities.temporal.startswith("temporal_"):
            # Extract year from temporal string if any
            match = re.search(r"(\d{4})", entities.temporal)
            if match and match.group(1) not in years:
                years.append(match.group(1))

        # 1. Administrative check
        if any(
            term in q_lower
            for term in [
                "system status",
                "api stats",
                "health check",
                "active model",
                "system health",
            ]
        ):
            return RetrievalPlan(
                RetrievalIntent.ADMINISTRATIVE,
                chunk_limit=2,
                use_multi_step=False,
                dense_weight=0.5,
                sparse_weight=0.5,
                retrieval_rounds=1,
                rerank_candidate_count=5,
                graph_expansion_enabled=False,
                temporal_range=years,
                context_token_budget=500,
                expansion_strategy={"depth": 0, "max_parents": 0, "max_children": 0},
                planner_confidence=1.0,
                entities=entities,
            )

        # 2. Comparison check
        if any(
            term in q_lower
            for term in [
                "compare",
                "difference between",
                "vs",
                "versus",
                "both",
                "conflict",
                "disagree",
                "contradict",
            ]
        ):
            return RetrievalPlan(
                RetrievalIntent.COMPARISON,
                chunk_limit=20,
                use_multi_step=True,
                dense_weight=0.7,
                sparse_weight=0.3,
                retrieval_rounds=3,
                rerank_candidate_count=40,
                graph_expansion_enabled=True,
                temporal_range=years,
                context_token_budget=4000,
                expansion_strategy={"depth": 1, "max_parents": 2, "max_children": 3},
                planner_confidence=0.9,
                entities=entities,
            )

        # 3. Timeline/Temporal check
        if entities.temporal or any(
            term in q_lower
            for term in [
                "when",
                "timeline",
                "deadline",
                "date",
                "calendar",
                "active period",
                "effective",
            ]
        ):
            return RetrievalPlan(
                RetrievalIntent.TIMELINE,
                chunk_limit=15,
                use_multi_step=True,
                dense_weight=0.8,
                sparse_weight=0.2,
                retrieval_rounds=3,
                rerank_candidate_count=30,
                graph_expansion_enabled=True,
                temporal_range=years,
                context_token_budget=3000,
                expansion_strategy={"depth": 1, "max_parents": 2, "max_children": 3},
                planner_confidence=0.9,
                entities=entities,
            )

        # 4. Exception check
        if entities.exception or any(
            term in q_lower
            for term in [
                "exception",
                "unless",
                "excluding",
                "except for",
                "waiver",
                "special permission",
            ]
        ):
            return RetrievalPlan(
                RetrievalIntent.EXCEPTION,
                chunk_limit=8,
                use_multi_step=True,
                dense_weight=0.6,
                sparse_weight=0.4,
                retrieval_rounds=2,
                rerank_candidate_count=20,
                graph_expansion_enabled=True,
                temporal_range=years,
                context_token_budget=2500,
                expansion_strategy={"depth": 1, "max_parents": 2, "max_children": 2},
                planner_confidence=0.85,
                entities=entities,
            )

        # 5. Definition check
        if (
            any(
                q_lower.startswith(prefix)
                for prefix in ["what is", "define", "what does", "meaning of"]
            )
            or "definition" in q_lower
        ):
            return RetrievalPlan(
                RetrievalIntent.DEFINITION,
                chunk_limit=3,
                use_multi_step=False,
                dense_weight=0.3,
                sparse_weight=0.7,
                retrieval_rounds=1,
                rerank_candidate_count=10,
                graph_expansion_enabled=False,
                temporal_range=years,
                context_token_budget=1000,
                expansion_strategy={"depth": 1, "max_parents": 1, "max_children": 1},
                planner_confidence=0.9,
                entities=entities,
            )

        # 6. Complex multi check
        if any(
            term in q_lower
            for term in [
                "procedure",
                "process",
                "steps",
                "how do i",
                "requirements for",
                "rules for",
            ]
        ):
            return RetrievalPlan(
                RetrievalIntent.COMPLEX_MULTI,
                chunk_limit=10,
                use_multi_step=True,
                dense_weight=0.6,
                sparse_weight=0.4,
                retrieval_rounds=2,
                rerank_candidate_count=20,
                graph_expansion_enabled=True,
                temporal_range=years,
                context_token_budget=3000,
                expansion_strategy={"depth": 1, "max_parents": 2, "max_children": 3},
                planner_confidence=0.8,
                entities=entities,
            )

        # 7. Standard fallback
        return RetrievalPlan(
            RetrievalIntent.STANDARD,
            chunk_limit=4,
            use_multi_step=False,
            dense_weight=0.5,
            sparse_weight=0.5,
            retrieval_rounds=1,
            rerank_candidate_count=10,
            graph_expansion_enabled=True,
            temporal_range=years,
            context_token_budget=2000,
            expansion_strategy={"depth": 1, "max_parents": 2, "max_children": 2},
            planner_confidence=0.8,
            entities=entities,
        )
