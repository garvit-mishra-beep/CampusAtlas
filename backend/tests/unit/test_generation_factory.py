"""LLM provider factory (brief §7)."""

from __future__ import annotations

import pytest
from app.core.config import get_settings
from app.generation.errors import GenerationDisabledError
from app.generation.factory import create_llm_provider
from app.generation.openai_compatible import OpenAICompatibleProvider


def _settings(*, base_url="http://x/v1", model="gpt-x", provider="openai"):
    s = get_settings()
    return s.model_copy(
        update={
            "generation": s.generation.model_copy(
                update={"base_url": base_url, "provider": provider}
            ),
            "models": s.models.model_copy(update={"generation_model": model}),
        }
    )


def test_builds_openai_compatible_provider() -> None:
    provider = create_llm_provider(_settings())
    assert isinstance(provider, OpenAICompatibleProvider)
    assert provider.name == "openai"
    assert provider.model == "gpt-x"


def test_disabled_when_unconfigured() -> None:
    with pytest.raises(GenerationDisabledError):
        create_llm_provider(_settings(base_url=""))
    with pytest.raises(GenerationDisabledError):
        create_llm_provider(_settings(model=""))


def test_unknown_provider_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown generation provider"):
        create_llm_provider(_settings(provider="mystery"))
