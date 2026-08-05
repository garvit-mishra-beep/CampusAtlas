"""Quiz Engine core — prompt, parsing, grounding/citation gate, artifact assembly.

These cover the pure, deterministic brain of the Quiz Engine (no retrieval, no
LLM): the parts that guarantee no ungrounded or fabricated question can survive.
"""

from __future__ import annotations

from app.context.types import Citation
from app.learning.quiz_builder import assemble_artifact, build_quiz_question
from app.learning.quiz_parser import ParsedQuestion, parse_quiz_questions
from app.learning.quiz_prompt import build_quiz_prompt
from app.learning.quiz_validation import validate_question
from app.learning.types import (
    BloomLevel,
    Difficulty,
    QuestionType,
    QuizOption,
    QuizRequest,
    estimate_seconds,
)

BLOCKS = [
    "Students must maintain seventy five percent attendance in every course component "
    "to remain eligible for the final assessment.",
]

REQUEST = QuizRequest(
    institution_id="11111111-1111-1111-1111-111111111111",
    topic="attendance",
    count=3,
    difficulty=Difficulty.MEDIUM,
    question_types=(QuestionType.MULTIPLE_CHOICE,),
)


def _citation() -> Citation:
    return Citation(
        chunk_id="chunk-1",
        document_id="doc-1",
        document_version_id="ver-1",
        section_path="1",
        section_heading="Attendance",
        heading_path=["Policies"],
        page_start=3,
        page_end=3,
    )


# --- prompt -----------------------------------------------------------------


def test_prompt_numbers_evidence_and_forbids_outside_knowledge() -> None:
    prompt = build_quiz_prompt(BLOCKS, REQUEST)
    assert prompt.version == "quiz-v1"
    assert prompt.messages[0].role == "system"
    assert "ONLY" in prompt.messages[0].content
    assert "[1]" in prompt.messages[1].content
    assert "attendance" in prompt.messages[1].content


# --- parsing ----------------------------------------------------------------


def test_parser_reads_array_strips_fence_and_extracts_markers() -> None:
    raw = """```json
    [{"type":"multiple_choice","prompt":"Minimum attendance?","correct_answer":"75%",
      "options":[{"id":"a","text":"75%"},{"id":"b","text":"50%"}],
      "explanation":"The policy requires seventy five percent [1].","bloom":"understand"}]
    ```"""
    parsed = parse_quiz_questions(raw)
    assert len(parsed) == 1
    assert parsed[0].type is QuestionType.MULTIPLE_CHOICE
    assert parsed[0].cited_markers == [1]
    assert len(parsed[0].options) == 2


def test_parser_drops_incomplete_items_and_survives_garbage() -> None:
    assert parse_quiz_questions("not json at all") == []
    raw = '[{"type":"true_false","prompt":"x"}]'  # missing answer + explanation
    assert parse_quiz_questions(raw) == []


def test_parser_reads_object_with_questions_key() -> None:
    raw = (
        '{"questions":[{"type":"short_answer","prompt":"Q","correct_answer":"A",'
        '"explanation":"grounded [1]"}]}'
    )
    assert len(parse_quiz_questions(raw)) == 1


# --- validation gate --------------------------------------------------------


def _q(**over: object) -> ParsedQuestion:
    base: dict[str, object] = {
        "type": QuestionType.MULTIPLE_CHOICE,
        "prompt": "Minimum attendance to sit the final?",
        "correct_answer": "75%",
        "explanation": "Students must maintain seventy five percent attendance [1].",
        "bloom": BloomLevel.UNDERSTAND,
        "cited_markers": [1],
        "options": [QuizOption("a", "75%"), QuizOption("b", "50%")],
        "learning_objective": None,
    }
    base.update(over)
    return ParsedQuestion(**base)  # type: ignore[arg-type]


def test_validation_keeps_a_grounded_cited_question() -> None:
    outcome = validate_question(_q(), BLOCKS)
    assert outcome.kept is True
    assert outcome.grounding_score >= 0.5


def test_validation_rejects_fabricated_citation() -> None:
    assert validate_question(_q(cited_markers=[2]), BLOCKS).reason == "fabricated_citation"


def test_validation_rejects_missing_citation() -> None:
    assert validate_question(_q(cited_markers=[]), BLOCKS).reason == "missing_citation"


def test_validation_rejects_mcq_answer_not_in_options() -> None:
    outcome = validate_question(_q(correct_answer="80%"), BLOCKS)
    assert outcome.reason == "answer_not_in_options"


def test_validation_rejects_too_few_options() -> None:
    outcome = validate_question(_q(options=[QuizOption("a", "75%")]), BLOCKS)
    assert outcome.reason == "too_few_options"


def test_validation_rejects_empty_explanation() -> None:
    outcome = validate_question(
        _q(type=QuestionType.SHORT_ANSWER, explanation="[1]", options=[]), BLOCKS
    )
    assert outcome.reason == "empty_explanation"


def test_validation_rejects_ungrounded_explanation() -> None:
    ungrounded = _q(
        correct_answer="Paris",
        explanation="The capital of France is Paris and it is beautiful [1].",
        options=[QuizOption("a", "Paris"), QuizOption("b", "Rome")],
    )
    assert validate_question(ungrounded, BLOCKS).reason == "insufficient_grounding"


# --- artifact assembly ------------------------------------------------------


def test_estimate_seconds_is_deterministic_by_bloom_and_type() -> None:
    assert estimate_seconds(BloomLevel.REMEMBER, QuestionType.TRUE_FALSE) < estimate_seconds(
        BloomLevel.EVALUATE, QuestionType.LONG_ANSWER
    )


def test_build_question_attaches_citation_ids_and_metadata() -> None:
    q = build_quiz_question(_q(), [_citation()], grounding_score=0.9, request=REQUEST)
    assert q.metadata.citation_ids == ["chunk-1"]
    assert q.metadata.grounding_score == 0.9
    assert q.options is not None


def test_assemble_artifact_is_reproducible_and_counts_rejections() -> None:
    q = build_quiz_question(_q(), [_citation()], grounding_score=0.9, request=REQUEST)
    a1 = assemble_artifact(REQUEST, [q], rejected_count=2, provider="p", model="m")
    a2 = assemble_artifact(REQUEST, [q], rejected_count=2, provider="p", model="m")
    assert a1.version == a2.version  # same inputs → same version (reproducible)
    assert a1.generated_count == 1 and a1.rejected_count == 2
    assert a1.grounding_score == 0.9
