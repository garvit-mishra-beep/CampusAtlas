"""TokenBudgetService — fit evidence into the token budget (brief §9, §16)."""

from __future__ import annotations

from app.context.budget import fit_budget
from app.context.types import AssemblyDecision, EvidenceBlock


class TokenBudgetService:
    def fit(
        self, blocks: list[EvidenceBlock], *, budget: int
    ) -> tuple[list[EvidenceBlock], list[EvidenceBlock], int, bool, list[AssemblyDecision]]:
        """Return (kept, dropped, token_total, over_budget, decisions)."""
        return fit_budget(blocks, budget=budget)
