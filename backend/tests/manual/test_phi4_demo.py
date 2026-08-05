"""Live demo: generate a grounded quiz with the local Ollama phi4-mini model.

This is NOT part of the gated suite — it needs a running Ollama and is skipped
unless RUN_OLLAMA_DEMO=1. It drives the *real* Quiz Orchestrator end-to-end
(real generation via Ollama → parse → grounding/citation validation → registry →
evaluation) against an in-memory SQLite DB and a single governed evidence block,
proving the phi4 link works through the CampusAtlas pipeline without Postgres.

Run:  RUN_OLLAMA_DEMO=1 .venv/Scripts/python.exe -m pytest tests/manual/test_phi4_demo.py -s
"""

from __future__ import annotations

import os
import uuid

import pytest

from app.core.config import get_settings
from app.generation.factory import create_llm_provider
from app.learning.quiz_orchestrator import QuizGenerationRequest, QuizOrchestratorService
from app.learning.types import Difficulty, QuestionType
from app.services.generation_service import GenerationService
from app.services.version_service import VersionService
from tests.integration.helpers import make_document, make_version
from tests.learning_fakes import FakeEvidenceRetriever, make_evidence

pytestmark = pytest.mark.asyncio

POLICY = (
    "Students must maintain at least 75% attendance in every course component to be eligible "
    "for that component's final examination. A student whose attendance falls below 75% in a "
    "component is barred from sitting the final examination for that component."
)


@pytest.mark.skipif(
    os.getenv("RUN_OLLAMA_DEMO") != "1", reason="set RUN_OLLAMA_DEMO=1 to run the live phi4 demo"
)
async def test_phi4_generates_a_grounded_quiz(session_factory, admin_user) -> None:
    async with session_factory() as session:
        doc = await make_document(session, actor_id=admin_user.id, title="Attendance Policy")
        version = await make_version(session, actor_id=admin_user.id, document_id=doc.id)
        await VersionService(session).publish_version(
            actor_id=admin_user.id, document_id=doc.id, version_id=version.id
        )

        settings = get_settings()
        provider = create_llm_provider(settings)  # real Ollama phi4-mini
        print(f"\n[demo] provider={provider.name} model={provider.model} base_url set")

        orchestrator = QuizOrchestratorService(
            session,
            settings=settings,
            retriever=FakeEvidenceRetriever(
                make_evidence([POLICY], document_version_id=str(version.id))
            ),
            generator=GenerationService(provider),
            provider_name=provider.name,
            model=provider.model,
        )

        result = await orchestrator.generate_quiz(
            QuizGenerationRequest(
                institution_id=uuid.uuid4(),
                topic="attendance eligibility for final exams",
                count=3,
                difficulty=Difficulty.MEDIUM,
                question_types=(QuestionType.MULTIPLE_CHOICE, QuestionType.TRUE_FALSE),
            )
        )

        if result.artifact is None:
            reason = result.quiz.reason if result.quiz else "unknown"
            print(f"\n[demo] REFUSED (reason={reason}) — phi4 produced no grounded question.")
            print("[demo] This is the trust gate working: nothing ungrounded reaches the client.")
            return

        art = result.artifact
        print(f"\n[demo] ✓ artifact {art.id} v={art.version}")
        print(f"[demo] status={art.status} lifecycle={art.lifecycle_state} "
              f"grounding={art.grounding_score} citation_coverage={art.citation_coverage} "
              f"evaluation_id={result.evaluation_id}")
        for i, q in enumerate(art.payload.get("questions", []), 1):
            print(f"\n[demo] Q{i} ({q['type']}): {q['prompt']}")
            for opt in q.get("options") or []:
                print(f"        - {opt['id']}) {opt['text']}")
            print(f"        answer: {q['correct_answer']}")
            print(f"        why:    {q['explanation']}")
        assert art.payload.get("questions"), "expected at least one grounded question"
