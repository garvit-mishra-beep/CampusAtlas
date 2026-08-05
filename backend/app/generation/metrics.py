"""Grounded-generation metrics (brief §16).

Structured records on the `app.metrics` logger. Never logs API keys, prompt
contents, or document contents (brief §17) — only counts, scores, and latencies.
"""

from __future__ import annotations

from app.core.logging import get_logger

_metrics_logger = get_logger("app.metrics")


def record_generation_metrics(
    *,
    provider: str,
    model: str,
    prompt_version: str,
    refused: bool,
    fallback_reason: str | None,
    grounding_score: float,
    unsupported_sentences: int,
    citation_count: int,
    fabricated_citations: int,
    validation_passed: bool,
    retries: int,
    prompt_tokens: int,
    completion_tokens: int,
    generation_ms: int,
    ttft_ms: int,
    injection_flags: int,
) -> None:
    tps = (completion_tokens / generation_ms * 1000) if generation_ms and completion_tokens else 0.0
    _metrics_logger.info(
        "generation.completed",
        extra={
            "metric": "grounded_generation",
            "provider": provider,
            "model": model,
            "prompt_version": prompt_version,
            "refused": refused,
            "fallback_reason": fallback_reason,
            "grounding_score": round(grounding_score, 4),
            "unsupported_sentences": unsupported_sentences,
            "citation_count": citation_count,
            "fabricated_citations": fabricated_citations,
            "validation_passed": validation_passed,
            "retries": retries,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "tokens_per_second": round(tps, 2),
            "generation_ms": generation_ms,
            "time_to_first_token_ms": ttft_ms,
            "injection_flags": injection_flags,
        },
    )
