"""Print raw Ollama output for the quiz prompt + why it passes/fails validation.

    RUN_OLLAMA_DEMO=1 .venv/Scripts/python.exe scripts/debug_phi4.py [model]
"""

from __future__ import annotations

import asyncio
import sys

from app.generation.openai_compatible import OpenAICompatibleProvider
from app.generation.types import GenerationConfig
from app.learning.quiz_parser import parse_quiz_questions
from app.learning.quiz_prompt import build_quiz_prompt
from app.learning.quiz_validation import validate_question
from app.learning.types import Difficulty, QuestionType, QuizRequest

POLICY = (
    "Students must maintain at least 75% attendance in every course component to be eligible "
    "for that component's final examination. A student whose attendance falls below 75% in a "
    "component is barred from sitting the final examination for that component."
)


async def main() -> None:
    model = sys.argv[1] if len(sys.argv) > 1 else "phi4-mini:latest"
    provider = OpenAICompatibleProvider(
        provider_name="ollama",
        model=model,
        base_url="http://localhost:11434/v1",
        api_key="ollama",
    )
    req = QuizRequest(
        institution_id="00000000-0000-4000-8000-000000000000",
        topic="attendance eligibility for final exams",
        count=3,
        difficulty=Difficulty.MEDIUM,
        question_types=(QuestionType.MULTIPLE_CHOICE,),
    )
    prompt = build_quiz_prompt([POLICY], req)
    config = GenerationConfig(
        temperature=0.0,
        top_p=1.0,
        max_output_tokens=1024,
        timeout_ms=120_000,
        grounding_threshold=0.5,
        max_retries=1,
    )
    completion = await provider.generate(prompt.messages, config)
    print(f"\n===== RAW OUTPUT ({model}) =====\n{completion.text}\n")
    parsed = parse_quiz_questions(completion.text)
    print(f"===== PARSED: {len(parsed)} question(s) =====")
    for i, pq in enumerate(parsed, 1):
        outcome = validate_question(pq, [POLICY])
        print(f"Q{i}: kept={outcome.kept} reason={outcome.reason} markers={pq.cited_markers}")


if __name__ == "__main__":
    asyncio.run(main())
