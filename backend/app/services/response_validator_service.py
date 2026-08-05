"""ResponseValidatorService — the final gate before a response ships (brief §11).

Combines the independent checks into one verdict:

* grounding passed (no unsupported factual sentence);
* no fabricated (out-of-range) citations;
* at least one citation present (a real answer must cite);
* language present, formatting clean (no leaked prompt/evidence delimiters).

The fixed refusal string is always valid (it cites nothing by design). If a real
answer fails, the caller retries once and then returns the refusal (rule #5, #8).
"""

from __future__ import annotations

from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.types import GroundingReport, Language, ValidationReport

_LEAK_MARKERS = ("<<<EVIDENCE", "EVIDENCE\n[", "You are CampusAtlas")


class ResponseValidatorService:
    def validate(
        self,
        *,
        text: str,
        grounding: GroundingReport,
        citation_count: int,
        fabricated: list[int],
        language: Language,
    ) -> ValidationReport:
        is_refusal = text.strip() == NOT_FOUND_RESPONSE
        reasons: list[str] = []

        grounding_passed = grounding.passed
        if not grounding_passed:
            reasons.append(f"{grounding.unsupported} unsupported sentence(s)")

        no_fabricated = not fabricated
        if fabricated:
            reasons.append(f"fabricated citations: {fabricated}")

        citations_present = is_refusal or citation_count > 0
        if not citations_present:
            reasons.append("no citations")

        language_valid = bool(text.strip())
        if not language_valid:
            reasons.append("empty response")

        formatting_valid = not any(marker in text for marker in _LEAK_MARKERS)
        if not formatting_valid:
            reasons.append("leaked prompt/evidence formatting")

        passed = is_refusal or (
            grounding_passed
            and no_fabricated
            and citations_present
            and language_valid
            and formatting_valid
        )
        return ValidationReport(
            passed=passed,
            citations_present=citations_present,
            grounding_passed=grounding_passed,
            no_fabricated_citations=no_fabricated,
            language_valid=language_valid,
            formatting_valid=formatting_valid,
            reasons=reasons,
        )
