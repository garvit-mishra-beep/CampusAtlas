"""ContextValidatorService + ResponseValidatorService (brief §2, §11)."""

from __future__ import annotations

from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.types import (
    GroundingReport,
    GroundingStatus,
    Language,
    SentenceGrounding,
)
from app.services.context_validator_service import ContextValidatorService
from app.services.response_validator_service import ResponseValidatorService

from tests.context_fixtures import make_block, make_package


def _grounding(status: GroundingStatus, score: float = 1.0) -> GroundingReport:
    return GroundingReport(
        sentences=[SentenceGrounding("s", status, 1.0, [1], "r")], grounding_score=score
    )


# --- context validation -----------------------------------------------------


def test_context_ok_when_sufficient_and_cited() -> None:
    pkg = make_package([make_block(content="rule")])
    ok, reasons = ContextValidatorService().validate(pkg)
    assert ok
    assert reasons == []


def test_context_rejected_when_insufficient() -> None:
    pkg = make_package([make_block(content="rule")], sufficient=False)
    ok, reasons = ContextValidatorService().validate(pkg)
    assert not ok
    assert reasons


def test_context_rejected_when_empty() -> None:
    pkg = make_package([])
    ok, reasons = ContextValidatorService().validate(pkg)
    assert not ok


# --- response validation ----------------------------------------------------


def test_grounded_cited_response_passes() -> None:
    report = ResponseValidatorService().validate(
        text="Students must maintain 75% attendance [1].",
        grounding=_grounding(GroundingStatus.GROUNDED),
        citation_count=1,
        fabricated=[],
        language=Language.EN,
    )
    assert report.passed


def test_refusal_is_always_valid() -> None:
    report = ResponseValidatorService().validate(
        text=NOT_FOUND_RESPONSE,
        grounding=GroundingReport([], 1.0),
        citation_count=0,
        fabricated=[],
        language=Language.EN,
    )
    assert report.passed


def test_unsupported_grounding_fails() -> None:
    report = ResponseValidatorService().validate(
        text="Made up claim [1].",
        grounding=_grounding(GroundingStatus.UNSUPPORTED, score=0.0),
        citation_count=1,
        fabricated=[],
        language=Language.EN,
    )
    assert not report.passed
    assert not report.grounding_passed


def test_fabricated_citation_fails() -> None:
    report = ResponseValidatorService().validate(
        text="Claim [99].",
        grounding=_grounding(GroundingStatus.GROUNDED),
        citation_count=0,
        fabricated=[99],
        language=Language.EN,
    )
    assert not report.passed
    assert not report.no_fabricated_citations


def test_missing_citations_fails() -> None:
    report = ResponseValidatorService().validate(
        text="A grounded but uncited answer.",
        grounding=_grounding(GroundingStatus.GROUNDED),
        citation_count=0,
        fabricated=[],
        language=Language.EN,
    )
    assert not report.passed
    assert not report.citations_present
