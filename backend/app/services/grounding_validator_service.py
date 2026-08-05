"""GroundingValidatorService — per-sentence grounding (brief §10, §15)."""

from __future__ import annotations

from app.context.types import ContextPackage
from app.generation.grounding import ground_response
from app.generation.types import GroundingReport, Language


class GroundingValidatorService:
    def validate(
        self, text: str, package: ContextPackage, *, language: Language, threshold: float
    ) -> GroundingReport:
        return ground_response(text, package, language=language, threshold=threshold)
