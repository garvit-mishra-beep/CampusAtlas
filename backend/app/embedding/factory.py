"""Embedding provider factory — the one place a concrete model is named.

Imported lazily so nothing but a process that actually embeds pays for torch.
"""

from __future__ import annotations

from app.core.config import Settings
from app.embedding.provider import EmbeddingProvider


def create_embedding_provider(settings: Settings) -> EmbeddingProvider:
    provider = settings.embedding.provider.lower()
    if provider in ("bge-m3", "bgem3"):
        from app.embedding.bgem3 import BGEM3Provider

        return BGEM3Provider(settings.embedding)
    raise ValueError(f"Unknown embedding provider: {settings.embedding.provider!r}")
