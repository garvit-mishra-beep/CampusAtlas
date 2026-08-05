"""RetrievalConfidenceModel — formalizes composite confidence scoring for RAG answers."""

from __future__ import annotations

from typing import Any

from app.context.types import ContextPackage
from app.generation.types import GroundingReport


class RetrievalConfidenceModel:
    def __init__(self, plan: Any | None = None) -> None:
        self.plan = plan

    def compute_composite_confidence(
        self, package: ContextPackage, grounding: GroundingReport | None
    ) -> float:
        # 1. Retrieval confidence
        retrieval_conf = package.confidence if package else 0.0

        # 2. Reranker confidence (mapped from cross encoder score if available)
        reranker_conf = 0.0
        if package and package.blocks:
            first_block = package.blocks[0]
            # Cross-encoder scores typically range from -1 to 1 or 0 to 1
            if first_block.cross_encoder_score is not None:
                ce_score = first_block.cross_encoder_score
                # Normalize cross-encoder score from [-1, 1] to [0, 1]
                reranker_conf = max(0.0, min(1.0, (ce_score + 1.0) / 2.0))

        # 3. Citation coverage
        citation_conf = package.citation_coverage if package else 1.0

        # 4. Grounding confidence
        grounding_conf = grounding.grounding_score if grounding else 0.0

        # 5. Planner confidence
        planner_conf = 0.8
        if self.plan and hasattr(self.plan, "planner_confidence"):
            planner_conf = self.plan.planner_confidence

        # Weights totaling 1.0
        w_retrieval = 0.15
        w_reranker = 0.25
        w_citation = 0.15
        w_grounding = 0.25
        w_planner = 0.20

        score = (
            (w_retrieval * retrieval_conf)
            + (w_reranker * reranker_conf)
            + (w_citation * citation_conf)
            + (w_grounding * grounding_conf)
            + (w_planner * planner_conf)
        )

        return float(round(score, 3))
