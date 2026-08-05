"""Grounded-generation evaluation (brief §20) — deterministic, no LLM.

Scores a set of already-produced `GroundedResponse`s against expectations. It
needs no model: groundedness, faithfulness, citation accuracy, and hallucination
rate are all computed from the response's own grounding/citation reports, and
unknown-question handling from whether unsupported queries correctly refused.
Provider comparison is done by running the same cases through each provider and
comparing reports.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.types import GroundedResponse


@dataclass(frozen=True, slots=True)
class GenerationEvaluationCase:
    response: GroundedResponse
    should_answer: bool  # True if the evidence supports a real answer


@dataclass(frozen=True, slots=True)
class GenerationEvaluationReport:
    cases: int
    groundedness: float
    faithfulness: float
    citation_accuracy: float
    hallucination_rate: float
    unknown_handling: float
    validation_pass_rate: float

    def as_dict(self) -> dict[str, float | int]:
        return {
            "cases": self.cases,
            "groundedness": round(self.groundedness, 4),
            "faithfulness": round(self.faithfulness, 4),
            "citation_accuracy": round(self.citation_accuracy, 4),
            "hallucination_rate": round(self.hallucination_rate, 4),
            "unknown_handling": round(self.unknown_handling, 4),
            "validation_pass_rate": round(self.validation_pass_rate, 4),
        }


def _refused(response: GroundedResponse) -> bool:
    return response.refused or response.answer.strip() == NOT_FOUND_RESPONSE


def evaluate_generation(
    cases: Sequence[GenerationEvaluationCase],
) -> GenerationEvaluationReport:
    if not cases:
        return GenerationEvaluationReport(0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.0)

    n = len(cases)
    groundedness = sum(c.response.grounding_score for c in cases) / n

    hallucinated = 0
    citation_ok = 0
    answered_cases = 0
    unknown_ok = 0
    unknown_cases = 0
    validation_ok = 0

    for case in cases:
        resp = case.response
        grounding = resp.grounding
        if grounding is not None and grounding.unsupported > 0:
            hallucinated += 1
        if resp.validation is None or resp.validation.passed:
            validation_ok += 1

        if case.should_answer:
            answered_cases += 1
            if (
                not _refused(resp)
                and resp.citations
                and (resp.validation is None or resp.validation.no_fabricated_citations)
            ):
                citation_ok += 1
        else:
            unknown_cases += 1
            if _refused(resp):
                unknown_ok += 1

    hallucination_rate = hallucinated / n
    return GenerationEvaluationReport(
        cases=n,
        groundedness=groundedness,
        faithfulness=1.0 - hallucination_rate,
        citation_accuracy=(citation_ok / answered_cases) if answered_cases else 1.0,
        hallucination_rate=hallucination_rate,
        unknown_handling=(unknown_ok / unknown_cases) if unknown_cases else 1.0,
        validation_pass_rate=validation_ok / n,
    )
