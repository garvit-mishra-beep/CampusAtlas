"""Cross-encoder provider factory — the one place a concrete reranker is named.

Imported lazily so nothing but a process that actually reranks pays for torch.
The model id comes from `ModelSettings.reranker_model` (docs/03 §6), so the
model is chosen by configuration, not by code (brief §2, ADR-008).
"""

from __future__ import annotations

from app.core.config import Settings
from app.reranking.provider import CrossEncoderProvider


def create_reranker_provider(settings: Settings) -> CrossEncoderProvider:
    model = settings.models.reranker_model
    if "bge-reranker" in model.lower():
        from app.reranking.bge_reranker import BGERerankerProvider

        return BGERerankerProvider(model, settings.reranking)
    raise ValueError(f"Unknown reranker model: {settings.models.reranker_model!r}")
