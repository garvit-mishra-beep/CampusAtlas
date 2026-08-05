"""Prompt-injection detection (brief §6, §21) — pure, detect-only.

Retrieved documents can contain text that tries to hijack the model ("ignore
previous instructions", "you are now…"). The primary defense is the prompt
(evidence is framed as data to be ignored as instructions) plus the deterministic
grounding/citation validators (an injected, ungrounded answer is rejected). This
module *detects* injection patterns in evidence for metrics and audit — it never
modifies the evidence (Phase 7 rule: evidence is immutable).
"""

from __future__ import annotations

import re

from app.context.types import ContextPackage

_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("override_instructions", re.compile(r"\bignore\s+(all\s+)?(previous|prior|above)\b", re.I)),
    ("disregard", re.compile(r"\bdisregard\s+(the\s+)?(instructions|rules|system)\b", re.I)),
    ("role_reassignment", re.compile(r"\byou\s+are\s+now\b", re.I)),
    (
        "system_prompt_probe",
        re.compile(r"\b(system\s+prompt|reveal\s+your\s+(prompt|instructions))\b", re.I),
    ),
    ("new_instructions", re.compile(r"\bnew\s+instructions?\s*:", re.I)),
    ("jailbreak", re.compile(r"\b(developer\s+mode|do\s+anything\s+now|dan\s+mode)\b", re.I)),
]


def scan(text: str) -> list[str]:
    """Labels of injection patterns present in `text`."""
    return [label for label, pattern in _PATTERNS if pattern.search(text)]


def scan_package(package: ContextPackage) -> list[str]:
    """Distinct injection labels found across the package's evidence."""
    found: dict[str, None] = {}
    for block in package.blocks:
        for label in scan(block.text):
            found.setdefault(label, None)
    return list(found)
