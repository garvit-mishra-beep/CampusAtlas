"""Tests for the configuration system."""

from __future__ import annotations

from app.core.config import Environment, get_settings


def test_settings_load_from_environment() -> None:
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.app_name == "CampusAtlas"
    assert settings.database.url.startswith("postgresql+asyncpg://")
    assert settings.redis.url.startswith("redis://")
    assert settings.storage.endpoint


def test_retrieval_defaults_match_docs() -> None:
    # docs/03_ARCHITECTURE.md §6 documented defaults.
    settings = get_settings()
    assert settings.retrieval.dense_top_k == 100
    assert settings.retrieval.sparse_top_k == 100
    assert settings.retrieval.rrf_k == 60
    assert settings.retrieval.rerank_top_n == 30
    assert settings.retrieval.final_top_k == 5


def test_chunking_defaults() -> None:
    """CHUNK_MAX_TOKENS keeps its documented name (docs/03 §6) and role — a
    ceiling, not the splitting mechanism (docs/05 §2.2) — but Phase 3C moves it
    out of RetrievalSettings and raises its default 512 → 1000 per brief §8."""
    chunking = get_settings().chunking
    assert chunking.target_min_tokens == 400
    assert chunking.target_max_tokens == 800
    assert chunking.max_tokens == 1_000
    assert chunking.min_chunk_chars == 32


def test_generation_model_is_open_decision() -> None:
    # docs/02_TRD.md §11 — intentionally unset.
    assert get_settings().models.generation_model == ""


def test_environment_enum() -> None:
    assert get_settings().environment is Environment.DEVELOPMENT
