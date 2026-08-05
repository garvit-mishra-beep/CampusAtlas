"""Deterministic fakes for testing the Quiz Orchestrator without the ML stack.

A fake evidence retriever returns a hand-built `QuizEvidence`, and a fake generator
returns canned JSON — so the full orchestration (validation → registry → evaluation)
runs end-to-end deterministically.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from app.context.types import Citation
from app.generation.types import GenerationConfig, LLMCompletion, LLMMessage
from app.learning.quiz_evidence import QuizEvidence


def make_citation(*, chunk_id: str = "chunk-1", document_version_id: str | None = None) -> Citation:
    return Citation(
        chunk_id=chunk_id,
        document_id="doc-1",
        document_version_id=document_version_id or str(uuid.uuid4()),
        section_path="1",
        section_heading="Attendance",
        heading_path=["Policies"],
        page_start=3,
        page_end=3,
        document_title="Attendance Policy",
        version_number=1,
    )


def make_evidence(
    block_texts: list[str], *, document_version_id: str | None = None, sufficient: bool = True
) -> QuizEvidence:
    dvid = document_version_id or str(uuid.uuid4())
    citations = [
        [make_citation(chunk_id=f"chunk-{i + 1}", document_version_id=dvid)]
        for i in range(len(block_texts))
    ]
    return QuizEvidence(block_texts=block_texts, block_citations=citations, sufficient=sufficient)


def quiz_json(questions: list[dict[str, Any]]) -> str:
    return json.dumps(questions)


class FakeEvidenceRetriever:
    def __init__(self, evidence: QuizEvidence) -> None:
        self._evidence = evidence
        self.calls = 0

    async def retrieve(self, **_kwargs: Any) -> QuizEvidence:
        self.calls += 1
        return self._evidence


class FakeQuizGenerator:
    """Returns a fixed body, or cycles through bodies across retries."""

    def __init__(self, *bodies: str) -> None:
        self._bodies = list(bodies) or ["[]"]
        self.calls = 0

    async def generate(self, messages: list[LLMMessage], config: GenerationConfig) -> LLMCompletion:
        body = self._bodies[min(self.calls, len(self._bodies) - 1)]
        self.calls += 1
        return LLMCompletion(text=body, prompt_tokens=10, completion_tokens=20, model="fake")
