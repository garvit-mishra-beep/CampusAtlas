"""ContextValidatorService — gate before the LLM (brief §2).

Verifies the `ContextPackage` is fit to generate from: sufficient, evidence
present, citations complete, tokens valid. If any check fails the LLM is NEVER
called — the engine returns the fixed refusal (rule #5). This is the cheapest and
most important guardrail: no context, no generation.
"""

from __future__ import annotations

from app.context.types import ContextPackage


class ContextValidatorService:
    def validate(self, package: ContextPackage) -> tuple[bool, list[str]]:
        """Return (ok, reasons). `ok` is False iff generation must be skipped."""
        reasons: list[str] = []
        if not package.sufficient:
            reasons.append("context marked insufficient")
        if not package.blocks:
            reasons.append("no evidence blocks")
        if package.citation_coverage < 1.0:
            reasons.append("incomplete citations")
        if package.blocks and package.token_count <= 0:
            reasons.append("zero token count")
        return (not reasons), reasons
