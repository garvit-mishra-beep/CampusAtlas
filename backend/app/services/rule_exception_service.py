"""RuleExceptionService — keep rule/exception/definition together (brief §4, §16)."""

from __future__ import annotations

from app.context.rule_exception import group_rule_exceptions
from app.context.types import AssemblyDecision, EvidenceBlock


class RuleExceptionService:
    def group(self, blocks: list[EvidenceBlock]) -> list[AssemblyDecision]:
        """Assign shared group ids to rule/exception/definition blocks so they are
        never separated downstream. Mutates `group_id` in place."""
        return group_rule_exceptions(blocks)
