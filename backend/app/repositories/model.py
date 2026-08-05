"""ModelRepository — the cross-encoder model lifecycle boundary (brief §11).

Infrastructure only: it owns *access* to the model (warm it, check its health,
report its identity) and nothing about *how* candidates are ranked. Services call
through this so the model's lifecycle has exactly one owner and the business
layer never touches the provider's construction directly.
"""

from __future__ import annotations

from app.reranking.provider import CrossEncoderProvider


class ModelRepository:
    def __init__(self, provider: CrossEncoderProvider) -> None:
        self._provider = provider

    @property
    def model_name(self) -> str:
        return self._provider.name

    @property
    def model_version(self) -> str:
        return self._provider.version

    async def warmup(self) -> None:
        await self._provider.warmup()

    async def health_check(self) -> bool:
        return await self._provider.health_check()
