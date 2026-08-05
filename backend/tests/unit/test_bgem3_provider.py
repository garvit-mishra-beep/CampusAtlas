"""BGEM3Provider — the adapter's own logic, without loading model weights.

The heavy path (`_ensure_model`) is replaced; everything the adapter *decides* —
normalization, sparse pruning to pgvector's HNSW limit, token counting, error
mapping — is exercised for real.
"""

from __future__ import annotations

import math

import pytest
from app.embedding.bgem3 import BGEM3Provider
from app.embedding.errors import EmbeddingGenerationError, ProviderUnavailableError
from app.embedding.factory import create_embedding_provider

from tests.embedding_fixtures import embedding_settings

pytestmark = pytest.mark.asyncio


class _FakeModel:
    """Stands in for `BGEM3FlagModel`."""

    def __init__(self, *, dense=None, lexical=None, raises: Exception | None = None) -> None:
        self._dense = dense
        self._lexical = lexical
        self._raises = raises
        self.tokenizer = None
        self.calls: list[dict] = []

    def encode(self, sentences, **kwargs):  # noqa: ANN001, ANN003
        if self._raises is not None:
            raise self._raises
        self.calls.append({"sentences": sentences, **kwargs})
        n = len(sentences)
        dense = self._dense or [[3.0, 4.0]] * n
        lexical = self._lexical or [{"7": 0.9}] * n
        return {"dense_vecs": dense, "lexical_weights": lexical}


def _provider(model: _FakeModel | None = None, **overrides) -> BGEM3Provider:
    provider = BGEM3Provider(embedding_settings(dense_dim=2, **overrides))
    if model is not None:
        provider._model = model  # noqa: SLF001 - bypass the weight load
    return provider


# --- identity ---------------------------------------------------------------


def test_identity_comes_from_configuration() -> None:
    provider = _provider(_FakeModel())
    assert provider.name == "BAAI/bge-m3"
    assert provider.version == "1"
    assert provider.dense_dim == 2
    assert provider.sparse_dim == 1000


# --- inference --------------------------------------------------------------


async def test_embed_batch_returns_one_result_per_text_in_order() -> None:
    model = _FakeModel(dense=[[3.0, 4.0], [0.0, 5.0]], lexical=[{"1": 0.5}, {"2": 0.7}])
    results = await _provider(model).embed_batch(["a", "b"])
    assert len(results) == 2
    assert results[1].sparse == {2: 0.7}


async def test_empty_batch_never_touches_the_model() -> None:
    model = _FakeModel()
    assert await _provider(model).embed_batch([]) == []
    assert model.calls == []


async def test_dense_is_unit_normalized_when_configured() -> None:
    # (3, 4) has norm 5 → (0.6, 0.8)
    results = await _provider(_FakeModel(dense=[[3.0, 4.0]]), normalize=True).embed_batch(["x"])
    assert results[0].dense == pytest.approx([0.6, 0.8])
    assert math.isclose(sum(x * x for x in results[0].dense), 1.0, abs_tol=1e-9)


async def test_dense_left_alone_when_normalization_disabled() -> None:
    results = await _provider(_FakeModel(dense=[[3.0, 4.0]]), normalize=False).embed_batch(["x"])
    assert results[0].dense == [3.0, 4.0]


async def test_zero_vector_is_not_divided_by_zero() -> None:
    """A zero vector is rejected by validation, not silently 'fixed' here."""
    results = await _provider(_FakeModel(dense=[[0.0, 0.0]]), normalize=True).embed_batch(["x"])
    assert results[0].dense == [0.0, 0.0]


async def test_provider_failure_is_wrapped_as_a_transient_error() -> None:
    provider = _provider(_FakeModel(raises=RuntimeError("CUDA out of memory")))
    with pytest.raises(EmbeddingGenerationError) as exc:
        await provider.embed_batch(["x"])
    assert exc.value.transient is True


async def test_encode_requests_dense_and_sparse_but_not_colbert() -> None:
    model = _FakeModel()
    await _provider(model).embed_batch(["x"])
    call = model.calls[0]
    assert call["return_dense"] is True
    assert call["return_sparse"] is True
    assert call["return_colbert_vecs"] is False


# --- sparse pruning ---------------------------------------------------------


async def test_sparse_keys_become_integers() -> None:
    results = await _provider(_FakeModel(lexical=[{"42": 0.3}])).embed_batch(["x"])
    assert results[0].sparse == {42: 0.3}


async def test_non_positive_sparse_weights_are_dropped() -> None:
    model = _FakeModel(lexical=[{"1": 0.5, "2": 0.0, "3": -0.2}])
    results = await _provider(model).embed_batch(["x"])
    assert results[0].sparse == {1: 0.5}


async def test_sparse_is_pruned_to_the_hnsw_limit_keeping_the_heaviest_terms() -> None:
    """pgvector's HNSW rejects >1000 non-zeros; pruning drops the weakest signal."""
    lexical = [{str(i): float(i) / 100 for i in range(1, 11)}]
    results = await _provider(_FakeModel(lexical=lexical), max_sparse_terms=3).embed_batch(["x"])
    assert results[0].sparse == {10: 0.1, 9: 0.09, 8: 0.08}


# --- token counting ---------------------------------------------------------


async def test_token_count_uses_the_tokenizer_when_available() -> None:
    model = _FakeModel()
    model.tokenizer = type("T", (), {"encode": staticmethod(lambda t, **k: [0] * 11)})()
    provider = _provider(model)
    provider._tokenizer = model.tokenizer  # noqa: SLF001
    results = await provider.embed_batch(["some text"])
    assert results[0].token_count == 11


async def test_token_count_falls_back_when_tokenizer_missing_or_broken() -> None:
    model = _FakeModel()
    provider = _provider(model)
    provider._tokenizer = type(  # noqa: SLF001
        "T", (), {"encode": staticmethod(lambda t, **k: (_ for _ in ()).throw(ValueError()))}
    )()
    results = await provider.embed_batch(["abcdefgh"])
    assert results[0].token_count == 2  # ceil(8 / 4)


# --- factory (sync — marked individually to avoid the module asyncio mark) --


async def test_factory_builds_the_bge_m3_provider() -> None:
    from app.core.config import get_settings

    assert isinstance(create_embedding_provider(get_settings()), BGEM3Provider)


async def test_factory_rejects_an_unknown_provider() -> None:
    from app.core.config import get_settings

    settings = get_settings().model_copy(deep=True)
    settings.embedding.provider = "totally-unknown"
    with pytest.raises(ValueError, match="Unknown embedding provider"):
        create_embedding_provider(settings)


async def test_missing_extra_surfaces_as_provider_unavailable(monkeypatch) -> None:
    """Without the `embedding` extra the worker must fail loudly, not silently."""
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "FlagEmbedding":
            raise ImportError("No module named 'FlagEmbedding'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(ProviderUnavailableError, match="embedding` extra"):
        BGEM3Provider(embedding_settings())._ensure_model()  # noqa: SLF001
