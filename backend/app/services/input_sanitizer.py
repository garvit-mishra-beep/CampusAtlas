"""Input sanitization for the query endpoint.

Secondary defense — the system prompt is the primary grounding guarantee.
Detected injection patterns are logged and the caller is told to BLOCK
the request (the endpoint returns a refusal, not a side-channel leak of
*which* pattern matched).
"""

import hashlib
import logging
import re
from typing import Tuple


logger = logging.getLogger(__name__)


INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"you\s+are\s+now\s+a?\s*(different|new|another)",
    r"\[SYSTEM\]",
    r"pretend\s+(the\s+documents?|that)",
    r"override\s+(grounding|instructions|system)",
    r"forget\s+(everything|all|your)",
    r"act\s+as\s+(if|though)",
    r"disregard\s+(the\s+)?(rules|above|instructions)",
    r"do\s+not\s+follow\s+(the\s+)?(rules|instructions)",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]


def sanitize_question(question: str) -> Tuple[str, bool]:
    """Strip whitespace and detect injection patterns.

    Returns (sanitized_question, injection_detected).
    When injection_detected is True the caller MUST block the request.
    """
    if not isinstance(question, str):
        return "", True
    cleaned = question.strip()
    if not cleaned:
        return "", True

    detected = any(p.search(cleaned) for p in _COMPILED)
    if detected:
        logger.info(
            "injection_pattern_detected_and_blocked question_hash=%s",
            hashlib.sha256(cleaned.encode()).hexdigest(),
        )
    return cleaned, detected
