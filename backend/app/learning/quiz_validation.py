"""Deterministic grounding + citation gate for generated questions.

A question is kept only if (a) every citation marker resolves to a real evidence
block (no fabrication), (b) for multiple-choice, the correct answer is one of the
options, and (c) its explanation is substantially supported by the cited evidence
(token overlap ≥ threshold). This is a deterministic, reproducible gate — the LLM
never has the final say on whether its own question is grounded. The full
GroundingValidatorService is additionally applied in the orchestrator path.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.generation.grounding import content_tokens
from app.learning.quiz_parser import ParsedQuestion
from app.learning.types import QuestionType

DEFAULT_THRESHOLD = 0.5


@dataclass(frozen=True, slots=True)
class ValidationOutcome:
    kept: bool
    grounding_score: float
    reason: str


def _tokens(text: str) -> set[str]:
    return set(content_tokens(text))


def validate_question(
    question: ParsedQuestion, block_texts: list[str], *, threshold: float = DEFAULT_THRESHOLD
) -> ValidationOutcome:
    n = len(block_texts)

    # (a) citations must be present and in range — no fabricated markers.
    if not question.cited_markers:
        return ValidationOutcome(False, 0.0, "missing_citation")
    if any(m < 1 or m > n for m in question.cited_markers):
        return ValidationOutcome(False, 0.0, "fabricated_citation")

    # (b) multiple-choice integrity.
    if question.type is QuestionType.MULTIPLE_CHOICE:
        if len(question.options) < 2:
            return ValidationOutcome(False, 0.0, "too_few_options")
        answer_norm = question.correct_answer.strip().lower()
        option_texts = {o.text.strip().lower() for o in question.options}
        option_ids = {o.id.strip().lower() for o in question.options}
        if answer_norm not in option_texts and answer_norm not in option_ids:
            return ValidationOutcome(False, 0.0, "answer_not_in_options")

    # (c) explanation must be substantially supported by the cited blocks.
    cited_tokens: set[str] = set()
    for m in question.cited_markers:
        cited_tokens |= _tokens(block_texts[m - 1])
    explanation_tokens = _tokens(question.explanation)
    if not explanation_tokens:
        return ValidationOutcome(False, 0.0, "empty_explanation")

    overlap = len(explanation_tokens & cited_tokens) / len(explanation_tokens)
    score = round(overlap, 4)
    if overlap < threshold:
        return ValidationOutcome(False, score, "insufficient_grounding")

    return ValidationOutcome(True, score, "ok")
