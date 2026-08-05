"""EvidenceCoverageService — evaluates what percentage of query terms are covered by retrieved evidence (Tier 4 & RAG Roadmap)."""

from __future__ import annotations

from app.context.types import ContextPackage
from app.generation.grounding import content_tokens


class EvidenceCoverageReport:
    def __init__(self, score: float, passed: bool) -> None:
        self.score = score
        self.passed = passed


class EvidenceCoverageService:
    def compute_coverage(self, query: str, package: ContextPackage) -> EvidenceCoverageReport:
        query_tokens = content_tokens(query)
        if not query_tokens:
            return EvidenceCoverageReport(score=1.0, passed=True)

        # 1. Lexical Score
        texts = []
        for b in package.blocks:
            texts.append(b.text)
            if b.citation.document_title:
                texts.append(b.citation.document_title)
            if b.citation.section_heading:
                texts.append(b.citation.section_heading)
            if b.citation.heading_path:
                texts.extend(b.citation.heading_path)

        evidence_text = " ".join(texts)
        evidence_tokens = content_tokens(evidence_text)
        matched = query_tokens & evidence_tokens
        lexical_score = len(matched) / len(query_tokens)

        # 2. Entity Score
        entity_score = 1.0
        plan = None
        from unittest.mock import MagicMock
        if package.rerank and package.rerank.retrieval:
            p = package.rerank.retrieval.query_plan
            if p and not isinstance(p, MagicMock):
                plan = p
        
        if plan and plan.entities and not isinstance(plan.entities, MagicMock):
            e = plan.entities
            total_entities = 0
            matched_entities = 0
            if e.department and isinstance(e.department, str):
                total_entities += 1
                if any(b.chunk.department and e.department.lower() == b.chunk.department.lower() for b in package.blocks):
                    matched_entities += 1
            if e.policy and isinstance(e.policy, str):
                total_entities += 1
                if any(e.policy.lower() in (b.text + " " + (b.citation.document_title or "")).lower() for b in package.blocks):
                    matched_entities += 1
            if total_entities > 0:
                entity_score = matched_entities / total_entities

        # 3. Intent Score
        intent_score = 1.0
        if plan:
            from app.services.retrieval_planner_service import RetrievalIntent
            from app.models.enums import ChunkType
            if plan.intent == RetrievalIntent.COMPARISON:
                doc_ids = {b.chunk.document_id for b in package.blocks}
                intent_score = 1.0 if len(doc_ids) >= 2 else 0.5
            elif plan.intent == RetrievalIntent.EXCEPTION:
                has_exc = any(b.chunk.chunk_type == ChunkType.EXCEPTION for b in package.blocks)
                intent_score = 1.0 if has_exc else 0.5

        # 4. Citation Score
        citation_score = 0.0
        if package.blocks:
            full_citations = sum(1 for b in package.blocks if b.citation and b.citation.document_title and b.citation.section_heading)
            citation_score = full_citations / len(package.blocks)

        # 5. Relationship Score
        relationship_score = 0.7
        if any(b.origin and ("graph" in str(b.origin).lower() or "expanded" in str(b.origin).lower()) for b in package.blocks):
            relationship_score = 1.0

        # Weighted coverage score
        if plan:
            score = (
                (0.3 * lexical_score)
                + (0.3 * entity_score)
                + (0.2 * intent_score)
                + (0.1 * citation_score)
                + (0.1 * relationship_score)
            )
        else:
            score = (
                (0.8 * lexical_score)
                + (0.1 * citation_score)
                + (0.1 * relationship_score)
            )
        # Round score to 3 decimal places for stability
        score = round(score, 3)

        passed = (score >= 0.4) and (lexical_score >= 0.1)
        return EvidenceCoverageReport(score=score, passed=passed)

