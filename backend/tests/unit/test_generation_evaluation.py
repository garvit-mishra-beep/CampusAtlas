"""Grounded-generation evaluation harness (brief §20)."""

from __future__ import annotations

from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.evaluation import GenerationEvaluationCase, evaluate_generation
from app.generation.types import (
    GroundedResponse,
    GroundingReport,
    GroundingStatus,
    Language,
    ResponseMode,
    SentenceGrounding,
    ValidationReport,
)

from tests.context_fixtures import make_block, make_package


def _response(*, refused, grounded, cited):
    block = make_block(content="Students must maintain 75% attendance.")
    pkg = make_package([block])
    if refused:
        grounding = None
        validation = None
        answer = NOT_FOUND_RESPONSE
        citations = []
    else:
        status = GroundingStatus.GROUNDED if grounded else GroundingStatus.UNSUPPORTED
        grounding = GroundingReport(
            [SentenceGrounding("s", status, 1.0, [1], "r")], 1.0 if grounded else 0.0
        )
        validation = ValidationReport(grounded, cited, grounded, True, True, True)
        answer = "Students must maintain 75% attendance [1]."
        citations = [block.citation] if cited else []
    return GroundedResponse(
        query="q",
        answer=answer,
        refused=refused,
        language=Language.EN,
        mode=ResponseMode.ANSWER,
        citations=citations,
        grounding=grounding,
        validation=validation,
        package=pkg,
    )


def test_perfect_run() -> None:
    cases = [
        GenerationEvaluationCase(
            _response(refused=False, grounded=True, cited=True), should_answer=True
        ),
        GenerationEvaluationCase(
            _response(refused=True, grounded=False, cited=False), should_answer=False
        ),
    ]
    report = evaluate_generation(cases)
    assert report.hallucination_rate == 0.0
    assert report.faithfulness == 1.0
    assert report.citation_accuracy == 1.0
    assert report.unknown_handling == 1.0


def test_hallucination_is_measured() -> None:
    cases = [
        GenerationEvaluationCase(
            _response(refused=False, grounded=False, cited=True), should_answer=True
        ),
    ]
    report = evaluate_generation(cases)
    assert report.hallucination_rate == 1.0
    assert report.faithfulness == 0.0


def test_empty_is_neutral() -> None:
    report = evaluate_generation([])
    assert report.cases == 0
    assert report.hallucination_rate == 0.0
