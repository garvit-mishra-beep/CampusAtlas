"""Assemble validated questions into a versioned, reproducible quiz artifact.

Ids and the artifact version are content hashes, so the same request against the
same corpus yields the same version — the reproducibility the artifact-store
design depends on.
"""

from __future__ import annotations

import hashlib

from app.context.types import Citation
from app.generation.types import Language
from app.learning.quiz_parser import ParsedQuestion
from app.learning.types import (
    LearningMetadata,
    QuizArtifact,
    QuizQuestion,
    QuizRequest,
    estimate_seconds,
)


def _hash(*parts: str) -> str:
    return hashlib.sha256("␟".join(parts).encode("utf-8")).hexdigest()


def build_quiz_question(
    parsed: ParsedQuestion,
    citations: list[Citation],
    grounding_score: float,
    request: QuizRequest,
) -> QuizQuestion:
    qid = _hash("q", request.topic, parsed.prompt, parsed.correct_answer)[:16]
    metadata = LearningMetadata(
        topic=request.topic,
        difficulty=request.difficulty,
        bloom=parsed.bloom,
        estimated_seconds=estimate_seconds(parsed.bloom, parsed.type),
        grounding_score=grounding_score,
        citation_ids=[c.chunk_id for c in citations],
        learning_objective=parsed.learning_objective,
    )
    return QuizQuestion(
        id=qid,
        type=parsed.type,
        prompt=parsed.prompt,
        correct_answer=parsed.correct_answer,
        explanation=parsed.explanation,
        citations=citations,
        metadata=metadata,
        options=parsed.options or None,
    )


def assemble_artifact(
    request: QuizRequest,
    questions: list[QuizQuestion],
    *,
    rejected_count: int,
    provider: str = "",
    model: str = "",
    prompt_version: str = "",
    refused: bool = False,
    reason: str | None = None,
) -> QuizArtifact:
    mean_grounding = (
        round(sum(q.metadata.grounding_score for q in questions) / len(questions), 4)
        if questions
        else 0.0
    )
    version = _hash(
        request.institution_id,
        request.topic,
        request.difficulty.value,
        *[f"{q.prompt}|{q.correct_answer}" for q in questions],
    )[:16]
    return QuizArtifact(
        topic=request.topic,
        institution_id=request.institution_id,
        language=request.language if isinstance(request.language, Language) else Language.EN,
        difficulty=request.difficulty,
        questions=questions,
        requested_count=request.count,
        generated_count=len(questions),
        rejected_count=rejected_count,
        grounding_score=mean_grounding,
        version=version,
        provider=provider,
        model=model,
        prompt_version=prompt_version,
        refused=refused,
        reason=reason,
    )
