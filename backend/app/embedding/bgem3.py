"""BGEM3Provider — the BGE-M3 adapter behind `EmbeddingProvider`.

This is the ONLY module in the codebase that knows BGE-M3 exists (ADR-003,
ADR-006). It lazily imports `FlagEmbedding` — which drags in torch — so the API
process never pays for the ML stack; only the worker does.

BGE-M3 produces dense and sparse in a single pass, which is precisely why it was
chosen: the two RRF legs (ADR-004) stay consistent by construction. Inference is
synchronous and CPU/GPU-bound, so it runs in a worker thread (ADR-002 keeps the
event loop free).

Sparse output is pruned to `EMBEDDING_MAX_SPARSE_TERMS` terms by weight — a hard
pgvector constraint (HNSW rejects `sparsevec` with >1000 non-zeros), not a
quality preference.
"""

from __future__ import annotations

import asyncio
import math
import threading
from typing import Any

from app.core.config import EmbeddingSettings
from app.core.logging import get_logger
from app.embedding.errors import EmbeddingGenerationError, ProviderUnavailableError
from app.embedding.provider import EmbeddingProvider, EmbeddingResult

_logger = get_logger(__name__)


class BGEM3Provider(EmbeddingProvider):
    def __init__(self, settings: EmbeddingSettings) -> None:
        self._settings = settings
        self._model: Any = None
        self._tokenizer: Any = None
        # Model construction is expensive and not thread-safe; guard the lazy init.
        self._lock = threading.Lock()

    # --- identity -------------------------------------------------------------

    @property
    def name(self) -> str:
        return self._settings.model

    @property
    def version(self) -> str:
        return self._settings.version

    @property
    def dense_dim(self) -> int:
        return self._settings.dense_dim

    @property
    def sparse_dim(self) -> int:
        return self._settings.sparse_dim

    # --- inference ------------------------------------------------------------

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        if not texts:
            return []
        return await asyncio.to_thread(self._encode, texts)

    def _encode(self, texts: list[str]) -> list[EmbeddingResult]:
        model = self._ensure_model()
        try:
            output = model.encode(
                texts,
                batch_size=self._settings.batch_size,
                max_length=self._settings.max_seq_length,
                return_dense=True,
                return_sparse=True,
                return_colbert_vecs=False,
            )
        except Exception as exc:  # noqa: BLE001 — normalize every backend failure
            raise EmbeddingGenerationError(f"BGE-M3 failed to embed batch: {exc}") from exc

        dense_vecs = output["dense_vecs"]
        lexical = output.get("lexical_weights") or [{} for _ in texts]

        results: list[EmbeddingResult] = []
        for text, dense, sparse in zip(texts, dense_vecs, lexical, strict=True):
            results.append(
                EmbeddingResult(
                    dense=self._normalize([float(x) for x in dense]),
                    sparse=self._prune_sparse(sparse),
                    token_count=self._count_tokens(text),
                )
            )
        return results

    def _ensure_model(self) -> Any:
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:  # pragma: no cover - double-checked lock
                return self._model
            try:
                import torch
                from FlagEmbedding import BGEM3FlagModel
            except ImportError as exc:
                raise ProviderUnavailableError(
                    "BGE-M3 requires the `embedding` extra (pip install '.[embedding]')."
                ) from exc

            if self._settings.threads > 0:
                torch.set_num_threads(self._settings.threads)

            _logger.info(
                "loading embedding model",
                extra={"model": self._settings.model, "device": self._settings.device},
            )
            try:
                self._model = BGEM3FlagModel(
                    self._settings.model,
                    normalize_embeddings=self._settings.normalize,
                    use_fp16=self._settings.use_fp16,
                    devices=self._settings.device,
                )
            except Exception as exc:  # noqa: BLE001 - weights missing / device error
                raise ProviderUnavailableError(
                    f"Could not load embedding model {self._settings.model!r}: {exc}"
                ) from exc
            self._tokenizer = getattr(self._model, "tokenizer", None)
            return self._model

    # --- post-processing ------------------------------------------------------

    def _normalize(self, vector: list[float]) -> list[float]:
        """Unit-normalize so cosine (docs/05 §3.1's `<=>`) is a dot product.

        BGE-M3 normalizes by default; this makes the guarantee ours rather than
        the library's, and it is cheap.
        """
        if not self._settings.normalize:
            return vector
        norm = math.sqrt(sum(x * x for x in vector))
        if norm == 0:
            return vector  # a zero vector is rejected by validation, not fixed here
        return [x / norm for x in vector]

    def _prune_sparse(self, weights: dict[str, float] | dict[int, float]) -> dict[int, float]:
        """Keep the highest-weight terms, up to the pgvector HNSW limit (ADR-006).

        FlagEmbedding returns token ids as strings; the index space is integer.
        Zero/negative weights carry no signal and are dropped.
        """
        items = [
            (int(term), float(weight)) for term, weight in weights.items() if float(weight) > 0.0
        ]
        limit = self._settings.max_sparse_terms
        if len(items) > limit:
            items.sort(key=lambda pair: pair[1], reverse=True)
            items = items[:limit]
        return dict(items)

    def _count_tokens(self, text: str) -> int:
        if self._tokenizer is not None:
            try:
                return len(self._tokenizer.encode(text, add_special_tokens=True))
            except Exception:  # noqa: BLE001 - tokenizer must never fail indexing
                pass
        # Fallback: the same heuristic the chunker uses to size chunks.
        return max(1, -(-len(text) // 4))
