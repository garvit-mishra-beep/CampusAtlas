"""Quiz Orchestrator — end-to-end observability (app.metrics pattern)."""

from __future__ import annotations

from app.core.logging import get_logger

_metrics_logger = get_logger("app.metrics")


def record_quiz_orchestration_metrics(
    *,
    outcome: str,  # success | refused_no_evidence | refused_all_rejected
    retrieval_ms: int,
    generation_ms: int,
    validation_ms: int,
    registry_ms: int,
    evaluation_ms: int,
    total_ms: int,
    questions_generated: int,
    questions_rejected: int,
    grounding_failures: int,
    citation_failures: int,
    duplicate_failures: int,
    deduplicated: bool,
    grounding_score: float,
    citation_coverage: float,
    artifact_version: str = "",
) -> None:
    _metrics_logger.info(
        f"quiz_orchestration.{outcome}",
        extra={
            "metric": "quiz_orchestration",
            "outcome": outcome,
            "retrieval_ms": retrieval_ms,
            "generation_ms": generation_ms,
            "validation_ms": validation_ms,
            "registry_ms": registry_ms,
            "evaluation_ms": evaluation_ms,
            "total_ms": total_ms,
            "questions_generated": questions_generated,
            "questions_rejected": questions_rejected,
            "grounding_failures": grounding_failures,
            "citation_failures": citation_failures,
            "duplicate_failures": duplicate_failures,
            "deduplicated": deduplicated,
            "grounding_score": round(grounding_score, 4),
            "citation_coverage": round(citation_coverage, 4),
            "artifact_version": artifact_version,
        },
    )


def record_flashcard_orchestration_metrics(
    *,
    outcome: str,
    retrieval_ms: int,
    generation_ms: int,
    validation_ms: int,
    registry_ms: int,
    evaluation_ms: int,
    total_ms: int,
    cards_generated: int,
    cards_rejected: int,
    grounding_failures: int,
    citation_failures: int,
    duplicate_failures: int,
    deduplicated: bool,
    grounding_score: float,
    citation_coverage: float,
    artifact_version: str = "",
) -> None:
    _metrics_logger.info(
        f"flashcard_orchestration.{outcome}",
        extra={
            "metric": "flashcard_orchestration",
            "outcome": outcome,
            "retrieval_ms": retrieval_ms,
            "generation_ms": generation_ms,
            "validation_ms": validation_ms,
            "registry_ms": registry_ms,
            "evaluation_ms": evaluation_ms,
            "total_ms": total_ms,
            "cards_generated": cards_generated,
            "cards_rejected": cards_rejected,
            "grounding_failures": grounding_failures,
            "citation_failures": citation_failures,
            "duplicate_failures": duplicate_failures,
            "deduplicated": deduplicated,
            "grounding_score": round(grounding_score, 4),
            "citation_coverage": round(citation_coverage, 4),
            "artifact_version": artifact_version,
        },
    )


def record_practice_orchestration_metrics(
    *,
    outcome: str,
    retrieval_ms: int,
    generation_ms: int,
    validation_ms: int,
    registry_ms: int,
    evaluation_ms: int,
    total_ms: int,
    questions_generated: int,
    questions_rejected: int,
    grounding_failures: int,
    citation_failures: int,
    duplicate_failures: int,
    deduplicated: bool,
    grounding_score: float,
    citation_coverage: float,
    artifact_version: str = "",
) -> None:
    _metrics_logger.info(
        f"practice_orchestration.{outcome}",
        extra={
            "metric": "practice_orchestration",
            "outcome": outcome,
            "retrieval_ms": retrieval_ms,
            "generation_ms": generation_ms,
            "validation_ms": validation_ms,
            "registry_ms": registry_ms,
            "evaluation_ms": evaluation_ms,
            "total_ms": total_ms,
            "questions_generated": questions_generated,
            "questions_rejected": questions_rejected,
            "grounding_failures": grounding_failures,
            "citation_failures": citation_failures,
            "duplicate_failures": duplicate_failures,
            "deduplicated": deduplicated,
            "grounding_score": round(grounding_score, 4),
            "citation_coverage": round(citation_coverage, 4),
            "artifact_version": artifact_version,
        },
    )
