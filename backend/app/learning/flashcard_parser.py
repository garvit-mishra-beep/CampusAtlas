"""Parse the LLM's JSON output into typed intermediate flashcards.

Tolerant of typical model quirks but strict about schema validation:
drops invalid card objects lacking front, back, or explanation text.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from app.learning.types import BloomLevel

_MARKER = re.compile(r"\[(\d{1,3})\]")


@dataclass(frozen=True, slots=True)
class ParsedFlashcard:
    front: str
    back: str
    explanation: str
    bloom: BloomLevel
    cited_markers: list[int]
    learning_objective: str | None = None


def _extract_json_array(text: str) -> Any:
    cleaned = text.strip()
    # Strip a ```json … ``` fence if present.
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1).strip()
    # Prefer an explicit array; fall back to an object with a "flashcards" key.
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start != -1 and end > start:
        try:
            return json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            pass
    try:
        obj = json.loads(cleaned)
    except json.JSONDecodeError:
        return None
    if isinstance(obj, dict) and isinstance(obj.get("flashcards"), list):
        return obj["flashcards"]
    return obj


def _bloom(value: Any) -> BloomLevel:
    try:
        return BloomLevel(str(value).lower())
    except ValueError:
        return BloomLevel.UNDERSTAND


def parse_flashcards(text: str) -> list[ParsedFlashcard]:
    data = _extract_json_array(text)
    if not isinstance(data, list):
        return []

    flashcards: list[ParsedFlashcard] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        front = str(item.get("front", "")).strip()
        back = str(item.get("back", "")).strip()
        explanation = str(item.get("explanation", "")).strip()
        if not (front and back and explanation):
            continue
        markers = sorted({int(m) for m in _MARKER.findall(explanation)})
        objective = item.get("learning_objective")
        flashcards.append(
            ParsedFlashcard(
                front=front,
                back=back,
                explanation=explanation,
                bloom=_bloom(item.get("bloom")),
                cited_markers=markers,
                learning_objective=str(objective).strip() if objective else None,
                )
            )
    return flashcards
