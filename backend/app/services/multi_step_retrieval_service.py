"""MultiStepRetrievalService — executes iterative multi-step query expansion and retrieval (Tier 1)."""

from __future__ import annotations

import re
from typing import Any

from app.retrieval.types import RetrievalRequest, RetrievalResult


class MultiStepRetrievalService:
    def __init__(self, retrieval_service: Any) -> None:
        self._retrieval_svc = retrieval_service

    async def retrieve_multi_step(self, request: RetrievalRequest, plan: Any) -> RetrievalResult:
        # 1. Run baseline retrieval (bypassing multi-step recursion)
        base_result = await self._retrieval_svc.retrieve(request, bypass_multi_step=True)

        if not plan.use_multi_step or len(base_result.candidates) >= plan.chunk_limit:
            return base_result

        # 2. Expand Query
        expansions = self.expand_query(request.query, plan)
        if not expansions:
            return base_result

        # 3. Retrieve Again & Merge
        merged_candidates = list(base_result.candidates)
        seen_chunk_ids = {str(c.chunk.id) for c in merged_candidates}

        # baseline is round 1, so we can execute at most retrieval_rounds - 1 expansion rounds
        max_expansion_rounds = max(0, plan.retrieval_rounds - 1)

        for expanded_query in expansions[:max_expansion_rounds]:
            import dataclasses

            new_request = dataclasses.replace(request, query=expanded_query)

            sub_res = await self._retrieval_svc.retrieve(new_request, bypass_multi_step=True)
            for c in sub_res.candidates:
                cid = str(c.chunk.id)
                if cid not in seen_chunk_ids:
                    seen_chunk_ids.add(cid)
                    merged_candidates.append(c)

            if len(merged_candidates) >= plan.chunk_limit:
                break

        # Slice to plan limit
        base_result.candidates = merged_candidates[: plan.chunk_limit]
        return base_result

    def expand_query(self, query: str, plan: Any) -> list[str]:
        q_lower = query.lower().strip()

        # Extract core keywords (remove question words and common stopwords)
        stop_words = {
            "what", "is", "the", "for", "of", "in", "a", "an", "to", "how", "do",
            "i", "show", "me", "find", "get", "list", "rules", "policy",
            "regulations", "circulars", "guidelines", "procedures", "details"
        }
        words = [w for w in re.findall(r"\b\w{3,}\b", q_lower) if w not in stop_words]
        topic = " ".join(words) if words else q_lower

        expansions = []

        # 1. Timeline specific expansions
        if plan and plan.intent == "timeline":
            expansions.extend([
                f"{topic} amendments",
                f"{topic} effective dates",
                f"{topic} active periods"
            ])

        # 2. Keyword-specific expansions
        if "attendance" in q_lower:
            expansions.extend([
                "minimum attendance",
                "attendance percentage",
                "short attendance",
                "attendance rules",
            ])
        elif "medical" in q_lower or "sick" in q_lower:
            expansions.extend(["medical leave exemption", "medical certificate rules"])
        elif "grade" in q_lower or "gpa" in q_lower:
            expansions.extend(["grading scale GPA", "passing grade requirements"])
        elif "exam" in q_lower or "test" in q_lower:
            expansions.extend(["examination policy", "make-up exam rules"])
        elif "refund" in q_lower or "fee" in q_lower:
            expansions.extend([
                "tuition fee structure refund", "fee payment policy", "refund rules"
            ])
        else:
            # Generic topic fallback expansions
            if topic:
                expansions.extend([
                    f"minimum {topic}",
                    f"{topic} percentage",
                    f"{topic} rules",
                    f"{topic} exemptions"
                ])

        unique = []
        for e in expansions:
            e_clean = e.strip()
            if e_clean.lower() != q_lower and e_clean.lower() not in [u.lower() for u in unique]:
                unique.append(e_clean)
        return unique
