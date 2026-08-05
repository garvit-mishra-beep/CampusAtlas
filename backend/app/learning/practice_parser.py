"""Parse the LLM's JSON output into intermediate practice questions.

Strictly validates schema, handling multiple question types including coding questions.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from app.learning.types import BloomLevel, QuestionType, QuizOption

_MARKER = re.compile(r"\[(\d{1,3})\]")


@dataclass(frozen=True, slots=True)
class ParsedPracticeQuestion:
    type: QuestionType
    prompt: str
    correct_answer: str
    explanation: str
    bloom: BloomLevel
    cited_markers: list[int]
    options: list[QuizOption] = field(default_factory=list)
    code_template: str | None = None
    test_cases: str | None = None
    learning_objective: str | None = None


def _extract_json_array(text: str) -> Any:
    cleaned = text.strip()
    # Strip a ```json … ``` fence if present.
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1).strip()
    # Prefer an explicit array; fall back to an object with a "questions" key.
    start = cleaned.find("[")
    end = cleaned.rfind("]"
    )
    if start != -1 and end > start:
        try:
            return json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            pass
    try:
        obj = json.loads(cleaned)
    except json.JSONDecodeError:
        return None
    if isinstance(obj, dict) and isinstance(obj.get("questions"), list):
        return obj["questions"]
    return obj


def _coerce_options(raw: Any) -> list[QuizOption]:
    options: list[QuizOption] = []
    if isinstance(raw, list):
        for i, opt in enumerate(raw):
            if isinstance(opt, dict) and opt.get("text"):
                oid = str(opt.get("id") or chr(ord("a") + i))
                options.append(QuizOption(id=oid, text=str(opt["text"]).strip()))
    return options


def _bloom(value: Any) -> BloomLevel:
    try:
        return BloomLevel(str(value).lower())
    except ValueError:
        return BloomLevel.UNDERSTAND


def parse_practice_questions(text: str) -> list[ParsedPracticeQuestion]:
    data = _extract_json_array(text)
    if not isinstance(data, list):
        return []

    questions: list[ParsedPracticeQuestion] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        prompt = str(item.get("prompt", "")).strip()
        answer = str(item.get("correct_answer", "")).strip()
        explanation = str(item.get("explanation", "")).strip()
        if not (prompt and answer and explanation):
            continue
        try:
            qtype = QuestionType(str(item.get("type", "")).lower())
        except ValueError:
            continue
        markers = sorted({int(m) for m in _MARKER.findall(explanation)})
        objective = item.get("learning_objective")
        
        # Coding question support
        template = item.get("code_template")
        tests = item.get("test_cases")

        questions.append(
            ParsedPracticeQuestion(
                type=qtype,
                prompt=prompt,
                correct_answer=answer,
                explanation=explanation,
                bloom=_bloom(item.get("bloom")),
                cited_markers=markers,
                options=_coerce_options(item.get("options")),
                code_template=str(template).strip() if template else None,
                test_cases=str(tests).strip() if tests else None,
                learning_objective=str(objective).strip() if objective else None,
            )
        )
    return questions
