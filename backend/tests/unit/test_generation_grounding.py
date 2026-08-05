"""Per-sentence grounding (brief §10)."""

from __future__ import annotations

from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.grounding import ground_response
from app.generation.types import GroundingStatus, Language

from tests.context_fixtures import make_block, make_package

EVIDENCE = "Students must maintain 75% attendance in every course to sit the exam."


def _pkg():
    return make_package([make_block(content=EVIDENCE)])


def test_verbatim_cited_sentence_is_grounded() -> None:
    report = ground_response(
        "Students must maintain 75% attendance in every course [1].",
        _pkg(),
        language=Language.EN,
        threshold=0.5,
    )
    assert report.passed
    assert report.unsupported == 0
    assert report.sentences[0].status is GroundingStatus.GROUNDED


def test_fabricated_number_is_unsupported() -> None:
    report = ground_response(
        "Students must maintain 90% attendance [1].", _pkg(), language=Language.EN, threshold=0.5
    )
    assert not report.passed
    assert report.unsupported == 1
    assert "90" in report.sentences[0].reason


def test_uncited_low_overlap_sentence_is_unsupported() -> None:
    report = ground_response(
        "The library closes at midnight during winter holidays.",
        _pkg(),
        language=Language.EN,
        threshold=0.5,
    )
    assert not report.passed


def test_refusal_is_grounded() -> None:
    report = ground_response(NOT_FOUND_RESPONSE, _pkg(), language=Language.EN, threshold=0.5)
    assert report.passed
    assert report.grounding_score == 1.0


def test_non_english_relies_on_citation() -> None:
    # A Hindi sentence cannot be lexically matched; a valid citation grounds it,
    # an uncited one is ambiguous (not rejected), a fabricated number is rejected.
    cited = ground_response(
        "छात्रों को 75% उपस्थिति चाहिए [1].", _pkg(), language=Language.HI, threshold=0.5
    )
    assert cited.passed
    uncited = ground_response(
        "छात्रों को उपस्थिति चाहिए।", _pkg(), language=Language.HI, threshold=0.5
    )
    assert uncited.passed  # ambiguous, not unsupported
    assert uncited.ambiguous >= 1
    bad = ground_response(
        "छात्रों को 88% उपस्थिति चाहिए [1].", _pkg(), language=Language.HI, threshold=0.5
    )
    assert not bad.passed  # fabricated figure caught even in Hindi
