"""Evaluation-platform domain types.

`GoldenCase` expresses expectations symbolically (document titles, sections,
answer fragments) so a dataset is corpus-independent and versionable, plus
optional chunk-id bindings for corpus-bound retrieval metrics. Reports are
machine-readable dataclasses with a content hash for tamper-evidence (rule #8,
brief §23).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class EvaluationScope(StrEnum):
    RETRIEVAL = "retrieval"
    RERANKING = "reranking"
    CONTEXT = "context"
    GENERATION = "generation"
    FULL = "full"


@dataclass(frozen=True, slots=True)
class GoldenCase:
    id: str
    query: str
    category: str  # attendance | fees | ... | unknown
    language: str  # en | hi | hinglish | roman_hindi
    should_answer: bool  # False for unknown/out-of-scope questions
    expected_document_titles: list[str] = field(default_factory=list)
    expected_sections: list[str] = field(default_factory=list)
    expected_answer_contains: list[str] = field(default_factory=list)
    expected_citations: list[str] = field(default_factory=list)
    expected_reasoning_path: list[str] = field(default_factory=list)
    # Optional corpus-bound bindings (retrieval Recall/MRR need these).
    relevant_chunk_ids: list[str] = field(default_factory=list)
    forbidden_chunk_ids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class CaseResult:
    """Per-case pipeline artifacts collected by the runner."""

    case_id: str
    should_answer: bool
    ranked_chunk_ids: list[str]  # final ranked order (post-rerank if in scope)
    baseline_chunk_ids: list[str]  # retrieval-only order (for rerank deltas)
    relevant_chunk_ids: list[str]
    forbidden_chunk_ids: list[str]
    governance_ok: bool
    explainable: bool
    latencies: dict[str, int] = field(default_factory=dict)
    # Optional deeper artifacts (kept as plain dicts of metrics, no ORM/LLM types).
    context_metrics: dict[str, float] | None = None
    generation_metrics: dict[str, float] | None = None
    refused: bool = False
    error: str | None = None


@dataclass(frozen=True, slots=True)
class EvaluationReport:
    run_id: str
    created_at: datetime
    dataset_name: str
    dataset_version: str
    dataset_checksum: str
    scope: EvaluationScope
    build_label: str
    case_count: int
    retrieval: dict[str, float]
    reranking: dict[str, float]
    context: dict[str, float]
    generation: dict[str, float]
    governance_accuracy: float
    hallucination_rate: float
    citation_accuracy: float
    explainability_coverage: float
    latency: dict[str, float]
    failures: list[dict[str, str]] = field(default_factory=list)

    def metrics_flat(self) -> dict[str, float]:
        """All scalar metrics under stage-prefixed keys (for regression/export)."""
        flat: dict[str, float] = {
            "governance_accuracy": self.governance_accuracy,
            "hallucination_rate": self.hallucination_rate,
            "citation_accuracy": self.citation_accuracy,
            "explainability_coverage": self.explainability_coverage,
        }
        for stage, metrics in (
            ("retrieval", self.retrieval),
            ("reranking", self.reranking),
            ("context", self.context),
            ("generation", self.generation),
            ("latency", self.latency),
        ):
            for key, value in metrics.items():
                flat[f"{stage}.{key}"] = value
        return flat

    def as_dict(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "created_at": self.created_at.isoformat(),
            "dataset_name": self.dataset_name,
            "dataset_version": self.dataset_version,
            "dataset_checksum": self.dataset_checksum,
            "scope": self.scope.value,
            "build_label": self.build_label,
            "case_count": self.case_count,
            "retrieval": self.retrieval,
            "reranking": self.reranking,
            "context": self.context,
            "generation": self.generation,
            "governance_accuracy": round(self.governance_accuracy, 4),
            "hallucination_rate": round(self.hallucination_rate, 4),
            "citation_accuracy": round(self.citation_accuracy, 4),
            "explainability_coverage": round(self.explainability_coverage, 4),
            "latency": self.latency,
            "failures": self.failures,
        }


def metrics_flat_from_dict(report: dict[str, object]) -> dict[str, float]:
    """Reconstruct the flat metric map from a stored `report.as_dict()` — used to
    compare a persisted baseline without rebuilding the full report object."""
    flat: dict[str, float] = {}
    for key in (
        "governance_accuracy",
        "hallucination_rate",
        "citation_accuracy",
        "explainability_coverage",
    ):
        value = report.get(key)
        if isinstance(value, int | float):
            flat[key] = float(value)
    for stage in ("retrieval", "reranking", "context", "generation", "latency"):
        stage_metrics = report.get(stage)
        if isinstance(stage_metrics, dict):
            for key, value in stage_metrics.items():
                if isinstance(value, int | float):
                    flat[f"{stage}.{key}"] = float(value)
    return flat


# --- direction of "better" for each metric family ---------------------------
# Metrics where lower is better; everything else is higher-is-better.
LOWER_IS_BETTER = frozenset(
    {"hallucination_rate", "generation.hallucination_rate", "generation.unsupported_claim_rate"}
)


@dataclass(frozen=True, slots=True)
class MetricDelta:
    metric: str
    baseline: float
    current: float
    delta: float
    regressed: bool
    improved: bool


@dataclass(frozen=True, slots=True)
class RegressionReport:
    baseline_run_id: str
    current_run_id: str
    deltas: list[MetricDelta]
    regressed: bool  # any metric regressed beyond tolerance

    @property
    def regressions(self) -> list[MetricDelta]:
        return [d for d in self.deltas if d.regressed]

    @property
    def improvements(self) -> list[MetricDelta]:
        return [d for d in self.deltas if d.improved]

    def as_dict(self) -> dict[str, object]:
        return {
            "baseline_run_id": self.baseline_run_id,
            "current_run_id": self.current_run_id,
            "regressed": self.regressed,
            "deltas": [
                {
                    "metric": d.metric,
                    "baseline": round(d.baseline, 4),
                    "current": round(d.current, 4),
                    "delta": round(d.delta, 4),
                    "regressed": d.regressed,
                    "improved": d.improved,
                }
                for d in self.deltas
            ],
        }


@dataclass(frozen=True, slots=True)
class QualityGateResult:
    passed: bool
    checks: dict[str, bool]
    failures: list[str]

    def as_dict(self) -> dict[str, object]:
        return {"passed": self.passed, "checks": self.checks, "failures": self.failures}
