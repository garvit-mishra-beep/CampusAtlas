"""Provider factory, ModelRepository, and the fake provider surface."""

from __future__ import annotations

import pytest
from app.core.config import get_settings
from app.repositories.model import ModelRepository
from app.reranking.bge_reranker import BGERerankerProvider
from app.reranking.factory import create_reranker_provider

from tests.reranking_fixtures import FakeCrossEncoderProvider

pytestmark = pytest.mark.asyncio


def test_factory_builds_bge_provider() -> None:
    provider = create_reranker_provider(get_settings())
    assert isinstance(provider, BGERerankerProvider)
    assert "bge-reranker" in provider.name.lower()


def test_factory_rejects_unknown_model() -> None:
    settings = get_settings()
    settings = settings.model_copy(
        update={"models": settings.models.model_copy(update={"reranker_model": "mystery-model"})}
    )
    with pytest.raises(ValueError, match="Unknown reranker model"):
        create_reranker_provider(settings)


async def test_model_repository_delegates() -> None:
    provider = FakeCrossEncoderProvider()
    repo = ModelRepository(provider)
    assert repo.model_name == "fake-reranker"
    assert repo.model_version == "1"
    assert await repo.health_check() is True
    await repo.warmup()
    assert provider.warmed is True


async def test_unavailable_provider_reports_unhealthy() -> None:
    repo = ModelRepository(FakeCrossEncoderProvider(unavailable=True))
    assert await repo.health_check() is False
