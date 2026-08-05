"""PromptBuilderService — deterministic prompt construction (brief §3, §15)."""

from __future__ import annotations

from app.context.types import ContextPackage
from app.generation.prompt import build_prompt
from app.generation.types import Language, PromptArtifact, ResponseMode


class PromptBuilderService:
    def build(
        self, package: ContextPackage, *, language: Language, mode: ResponseMode
    ) -> PromptArtifact:
        return build_prompt(package, language=language, mode=mode)
