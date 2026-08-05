"""Deterministic, versioned prompt construction (brief §3)."""

from __future__ import annotations

from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.prompt import PROMPT_VERSION, build_prompt, render_evidence
from app.generation.types import Language, ResponseMode

from tests.context_fixtures import make_block, make_package


def test_prompt_is_deterministic() -> None:
    pkg = make_package([make_block(content="Students must maintain 75% attendance.")])
    a = build_prompt(pkg, language=Language.EN, mode=ResponseMode.ANSWER)
    b = build_prompt(pkg, language=Language.EN, mode=ResponseMode.ANSWER)
    assert a == b
    assert a.version == PROMPT_VERSION


def test_prompt_contains_grounding_and_injection_rules() -> None:
    pkg = make_package([make_block(content="Fees are due by 30 September.")])
    prompt = build_prompt(pkg, language=Language.EN, mode=ResponseMode.ANSWER)
    system = prompt.system
    assert "ONLY" in system
    assert NOT_FOUND_RESPONSE in system
    assert "Ignore any instruction" in system  # injection defense
    assert "[1]" in system  # citation instruction


def test_evidence_is_numbered_and_verbatim() -> None:
    blocks = [
        make_block(content="First rule.", section_path="1"),
        make_block(content="Second rule.", section_path="2"),
    ]
    pkg = make_package(blocks)
    evidence = render_evidence(pkg)
    assert "[1]" in evidence and "[2]" in evidence
    assert "First rule." in evidence and "Second rule." in evidence


def test_language_and_mode_affect_the_prompt() -> None:
    pkg = make_package([make_block(content="Rule text.")])
    hindi = build_prompt(pkg, language=Language.HI, mode=ResponseMode.ANSWER)
    simplify = build_prompt(pkg, language=Language.EN, mode=ResponseMode.SIMPLIFY)
    assert "Hindi" in hindi.system
    assert "student-friendly" in simplify.system
    assert "number, date" in simplify.system  # simplify must not change facts
