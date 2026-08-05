"""Readability proxies + score aggregation (brief §8, §1)."""

from __future__ import annotations

from app.evaluation.aggregator import aggregate
from app.evaluation.golden import GoldenDataset
from app.evaluation.readability import (
    meaning_preservation,
    numbers_preserved,
    reading_difficulty,
)
from app.evaluation.types import CaseResult, EvaluationScope

# --- readability ------------------------------------------------------------


def test_reading_difficulty_is_positive() -> None:
    assert reading_difficulty("Students must maintain seventy five percent attendance.") > 0
    assert reading_difficulty("") == 0.0


def test_numbers_must_be_preserved() -> None:
    assert numbers_preserved(
        "You need 75% attendance by 30 September.", "Need 75% by 30 September."
    )
    assert not numbers_preserved("You need 75% attendance.", "You need 90% attendance.")


def test_meaning_preservation_overlap() -> None:
    assert meaning_preservation("attendance rule for exams", "attendance rule for exams") == 1.0
    assert meaning_preservation("attendance rule", "totally different words here") < 0.5


# --- aggregator -------------------------------------------------------------


def _case(
    cid,
    *,
    should_answer=True,
    ranked=None,
    relevant=None,
    forbidden=None,
    governance_ok=True,
    gen=None,
    refused=False,
):  # noqa: ANN001, ANN002
    return CaseResult(
        case_id=cid,
        should_answer=should_answer,
        ranked_chunk_ids=ranked or [],
        baseline_chunk_ids=ranked or [],
        relevant_chunk_ids=relevant or [],
        forbidden_chunk_ids=forbidden or [],
        governance_ok=governance_ok,
        explainable=True,
        latencies={"pipeline": 40},
        generation_metrics=gen,
        refused=refused,
    )


def _dataset() -> GoldenDataset:
    return GoldenDataset(name="t", version="1", cases=[])


def test_aggregate_computes_stage_and_intrinsic_metrics() -> None:
    results = [
        _case(
            "a",
            ranked=["c1", "c2"],
            relevant=["c1"],
            gen={"grounding_score": 1.0, "hallucinated": 0.0, "citation_ok": 1.0},
        ),
        _case("u", should_answer=False, gen={"grounding_score": 1.0}, refused=True),
    ]
    report = aggregate(
        results, dataset=_dataset(), scope=EvaluationScope.FULL, run_id="r", build_label="b"
    )
    assert report.governance_accuracy == 1.0
    assert report.hallucination_rate == 0.0
    assert report.citation_accuracy == 1.0
    assert report.explainability_coverage == 1.0
    assert report.retrieval["recall_at_1"] == 1.0
    assert report.generation["unknown_handling"] == 1.0


def test_governance_leak_lowers_accuracy_and_lists_failure() -> None:
    results = [
        _case("ok", ranked=["c1"], relevant=["c1"]),
        _case("leak", ranked=["bad"], forbidden=["bad"], governance_ok=False),
    ]
    report = aggregate(
        results, dataset=_dataset(), scope=EvaluationScope.CONTEXT, run_id="r", build_label="b"
    )
    assert report.governance_accuracy == 0.5
    assert any(f["case_id"] == "leak" for f in report.failures)
