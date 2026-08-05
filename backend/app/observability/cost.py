"""Cost monitoring (brief §7) — token + cost accounting from the metric counters.

Derives token totals and estimated USD cost from the cumulative counters the
ingest handler builds (prompt/completion/embedding tokens). Prices are
configuration; with the default 0 prices the summary reports token volumes and a
zero cost — real prices are a config change, not a code change.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from app.core.config import ObservabilitySettings
from app.observability.registry import MetricsRegistry


@dataclass(frozen=True, slots=True)
class CostSummary:
    prompt_tokens: float
    completion_tokens: float
    embedding_tokens: float
    total_tokens: float
    llm_cost_usd: float
    embedding_cost_usd: float
    total_cost_usd: float
    requests: float
    cache_hits: float

    def as_dict(self) -> dict[str, float]:
        return {k: round(v, 6) for k, v in asdict(self).items()}


class CostTracker:
    def __init__(self, settings: ObservabilitySettings) -> None:
        self._s = settings

    def summary(self, registry: MetricsRegistry) -> CostSummary:
        prompt = registry.counter_value("campusatlas_grounded_generation_prompt_tokens_sum")
        completion = registry.counter_value("campusatlas_grounded_generation_completion_tokens_sum")
        embedding = registry.counter_value("campusatlas_indexing_batch_token_total_sum")
        llm_cost = (
            prompt / 1000 * self._s.prompt_token_cost_per_1k
            + completion / 1000 * self._s.completion_token_cost_per_1k
        )
        embedding_cost = embedding / 1000 * self._s.embedding_token_cost_per_1k
        return CostSummary(
            prompt_tokens=prompt,
            completion_tokens=completion,
            embedding_tokens=embedding,
            total_tokens=prompt + completion + embedding,
            llm_cost_usd=llm_cost,
            embedding_cost_usd=embedding_cost,
            total_cost_usd=llm_cost + embedding_cost,
            requests=registry.counter_value("campusatlas_api_requests_total"),
            cache_hits=registry.counter_value("campusatlas_retrieval_cache_hit_sum"),
        )
