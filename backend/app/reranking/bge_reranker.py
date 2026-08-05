"""BGERerankerProvider — the bge-reranker-v2-m3 adapter behind CrossEncoderProvider.

This is the ONLY module that knows bge-reranker-v2-m3 exists (brief §2, ADR-008).
It lazily imports `FlagEmbedding` — which drags in torch — so importing the
reranking package never pays for the ML stack; only a process that actually
reranks does.

Inference is synchronous and CPU/GPU-bound, so it runs in a worker thread
(`asyncio.to_thread`) to keep the event loop free — the same pattern as
`BGEM3Provider`. The provider returns **raw** logits (`normalize=False`);
calibration is the business layer's job (brief §5).

Failure handling (brief §21): a missing extra or unloadable weights raises
`ModelUnavailableError`; an inference failure raises `BatchInferenceError`. Both
are recoverable — the orchestrator falls back to the Hybrid ordering.
"""

from __future__ import annotations

import asyncio
import threading
import time
from typing import Any

from app.core.config import RerankingSettings
from app.core.logging import get_logger
from app.reranking import metrics
from app.reranking.errors import BatchInferenceError, ModelUnavailableError
from app.reranking.provider import CrossEncoderProvider, RerankPair

_logger = get_logger(__name__)


class BGERerankerProvider(CrossEncoderProvider):
    def __init__(self, model_name: str, settings: RerankingSettings) -> None:
        self._model_name = model_name
        self._settings = settings
        self._model: Any = None
        # Model construction is expensive and not thread-safe; guard the lazy init.
        self._lock = threading.Lock()

    # --- identity -------------------------------------------------------------

    @property
    def name(self) -> str:
        return self._model_name

    @property
    def version(self) -> str:
        # Reranking-contract version: passage construction + calibration. Bump
        # if either changes so audit logs can tell reranked sets apart.
        return "1"

    # --- lifecycle ------------------------------------------------------------

    async def warmup(self) -> None:
        """Load the model and run one throwaway score so the first real query is
        warm (brief §2, §17). Idempotent; never raises past normalization."""
        await asyncio.to_thread(self._ensure_model)
        await self.score_batch([RerankPair(query="warmup", passage="warmup")])

    async def health_check(self) -> bool:
        try:
            await asyncio.to_thread(self._ensure_model)
        except ModelUnavailableError:
            return False
        return self._model is not None

    # --- inference ------------------------------------------------------------

    async def score_batch(self, pairs: list[RerankPair]) -> list[float]:
        if not pairs:
            return []
        return await asyncio.to_thread(self._score, pairs)

    def _score(self, pairs: list[RerankPair]) -> list[float]:
        model = self._ensure_model()
        inputs = [[p.query, p.passage] for p in pairs]
        try:
            raw = model.compute_score(
                inputs,
                batch_size=self._settings.batch_size,
                max_length=self._settings.max_seq_length,
                normalize=False,  # raw logits — calibration is the service's job
            )
        except Exception as exc:  # noqa: BLE001 — normalize every backend failure
            raise BatchInferenceError(f"bge-reranker failed to score batch: {exc}") from exc
        # compute_score returns a bare float for a single pair.
        if isinstance(raw, int | float):
            return [float(raw)]
        return [float(x) for x in raw]

    def _ensure_model(self) -> Any:
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:  # pragma: no cover - double-checked lock
                return self._model
            try:
                from FlagEmbedding import FlagReranker
            except ImportError as exc:
                raise ModelUnavailableError(
                    "bge-reranker requires the `embedding` extra " "(pip install '.[embedding]')."
                ) from exc

            started = time.perf_counter()
            _logger.info(
                "loading reranker model",
                extra={"model": self._model_name, "device": self._settings.device},
            )
            try:
                self._model = FlagReranker(
                    self._model_name,
                    use_fp16=self._settings.use_fp16,
                    devices=self._settings.device,
                )
            except Exception as exc:  # noqa: BLE001 - weights missing / device error
                raise ModelUnavailableError(
                    f"Could not load reranker model {self._model_name!r}: {exc}"
                ) from exc
            metrics.record_model_load(
                model=self._model_name,
                duration_ms=int((time.perf_counter() - started) * 1000),
                device=self._settings.device,
            )
            return self._model
