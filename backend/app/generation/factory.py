"""LLM provider factory — the one place a concrete backend is named.

All supported backends (OpenAI, Ollama, vLLM, OpenRouter) speak the OpenAI-
compatible protocol, so they share one adapter selected by `base_url`. The model
id comes from `ModelSettings.generation_model` (docs/03 §6). Raises if generation
is unconfigured, so the API can surface a clear 503 rather than calling a
non-existent endpoint.
"""

from __future__ import annotations

from app.core.config import Settings
from app.generation.errors import GenerationDisabledError
from app.generation.provider import LLMProvider

_SUPPORTED = {"openai", "ollama", "vllm", "openrouter", "openai-compatible"}


def create_llm_provider(settings: Settings) -> LLMProvider:
    gen = settings.generation
    model = settings.models.generation_model
    if not gen.base_url or not model:
        raise GenerationDisabledError(
            "generation requires GENERATION_BASE_URL and GENERATION_MODEL to be set."
        )
    if gen.provider.lower() not in _SUPPORTED:
        raise ValueError(f"Unknown generation provider: {gen.provider!r}")

    from app.generation.openai_compatible import OpenAICompatibleProvider

    return OpenAICompatibleProvider(
        provider_name=gen.provider.lower(),
        model=model,
        base_url=gen.base_url,
        api_key=gen.api_key,
    )
