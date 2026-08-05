"""Canonical constants for grounded generation.

`NOT_FOUND_RESPONSE` is the exact, fixed string docs/05 §5 mandates when evidence
is insufficient. It stays canonical English even for Hindi/Hinglish requests
(ADR-010 D5): a stable, unspoofable sentinel that Phase 9 evaluation can detect
and that an injected document cannot fake into an answer.
"""

from __future__ import annotations

NOT_FOUND_RESPONSE = "Information not found in the university database."
