"""Serialization of quiz artifacts to plain JSON.

The same dict shape is stored as the registry `payload` and returned by the API —
one representation, so what is persisted is exactly what the student receives.
Internal evidence text is never included; only resolved citation metadata is.
"""

from __future__ import annotations

from typing import Any

from app.context.types import Citation
from app.learning.types import (
    QuizArtifact,
    QuizQuestion,
    FlashcardArtifact,
    PracticeArtifact,
    PracticeQuestion,
)


def citation_to_dict(c: Citation) -> dict[str, Any]:
    return {
        "chunk_id": c.chunk_id,
        "document_id": c.document_id,
        "document_version_id": c.document_version_id,
        "section_path": c.section_path,
        "section_heading": c.section_heading,
        "heading_path": list(c.heading_path),
        "page_start": c.page_start,
        "page_end": c.page_end,
        "document_title": c.document_title,
        "version_number": c.version_number,
    }


def question_to_dict(q: QuizQuestion) -> dict[str, Any]:
    return {
        "id": q.id,
        "type": q.type.value,
        "prompt": q.prompt,
        "correct_answer": q.correct_answer,
        "explanation": q.explanation,
        "options": [{"id": o.id, "text": o.text} for o in q.options] if q.options else None,
        "citations": [citation_to_dict(c) for c in q.citations],
        "metadata": {
            "topic": q.metadata.topic,
            "difficulty": q.metadata.difficulty.value,
            "bloom": q.metadata.bloom.value,
            "estimated_seconds": q.metadata.estimated_seconds,
            "grounding_score": q.metadata.grounding_score,
            "citation_ids": list(q.metadata.citation_ids),
            "learning_objective": q.metadata.learning_objective,
        },
    }


def quiz_to_payload(quiz: QuizArtifact) -> dict[str, Any]:
    return {
        "topic": quiz.topic,
        "difficulty": quiz.difficulty.value,
        "language": quiz.language.value,
        "questions": [question_to_dict(q) for q in quiz.questions],
    }


def flashcard_to_payload(artifact: FlashcardArtifact) -> dict[str, Any]:
    return {
        "topic": artifact.topic,
        "difficulty": artifact.difficulty.value,
        "language": artifact.language.value,
        "flashcards": [
            {
                "id": card.id,
                "front": card.front,
                "back": card.back,
                "explanation": card.explanation,
                "citations": [citation_to_dict(c) for c in card.citations],
                "metadata": {
                    "topic": card.metadata.topic,
                    "difficulty": card.metadata.difficulty.value,
                    "bloom": card.metadata.bloom.value,
                    "estimated_seconds": card.metadata.estimated_seconds,
                    "grounding_score": card.metadata.grounding_score,
                    "citation_ids": list(card.metadata.citation_ids),
                    "learning_objective": card.metadata.learning_objective,
                },
            }
            for card in artifact.flashcards
        ],
    }


def practice_question_to_dict(q: PracticeQuestion) -> dict[str, Any]:
    return {
        "id": q.id,
        "type": q.type.value,
        "prompt": q.prompt,
        "correct_answer": q.correct_answer,
        "explanation": q.explanation,
        "options": [{"id": o.id, "text": o.text} for o in q.options] if q.options else None,
        "code_template": q.code_template,
        "test_cases": q.test_cases,
        "citations": [citation_to_dict(c) for c in q.citations],
        "metadata": {
            "topic": q.metadata.topic,
            "difficulty": q.metadata.difficulty.value,
            "bloom": q.metadata.bloom.value,
            "estimated_seconds": q.metadata.estimated_seconds,
            "grounding_score": q.metadata.grounding_score,
            "citation_ids": list(q.metadata.citation_ids),
            "learning_objective": q.metadata.learning_objective,
        },
    }


def practice_to_payload(artifact: PracticeArtifact) -> dict[str, Any]:
    return {
        "topic": artifact.topic,
        "bloom": artifact.bloom.value,
        "language": artifact.language.value,
        "questions": [practice_question_to_dict(q) for q in artifact.questions],
    }
