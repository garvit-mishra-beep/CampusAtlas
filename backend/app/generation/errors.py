"""Grounded-generation failure taxonomy.

* **Recoverable** (`ProviderUnavailableError`, `GenerationTimeoutError`,
  `RateLimitError`, `MalformedResponseError`) — the LLM could not produce a
  usable completion. The engine degrades to the fixed refusal
  (`NOT_FOUND_RESPONSE`) — never a fabricated answer (brief §19, rule #5).

* **Validation** (`GenerationValidationError`) — a completion failed grounding or
  citation validation and no retry remained; the engine returns the refusal.

* **Config** (`GenerationDisabledError`) — generation is not enabled/configured;
  the API surfaces 503 (distinct from "no evidence").
"""

from __future__ import annotations


class GenerationError(Exception):
    """Base class for generation failures."""

    status_code = 503


class ProviderUnavailableError(GenerationError):
    """The LLM provider could not be reached or constructed. Recoverable → refuse."""


class GenerationTimeoutError(GenerationError):
    """Generation exceeded the configured timeout. Recoverable → refuse."""


class RateLimitError(GenerationError):
    """The provider rate-limited the request. Recoverable → refuse."""


class MalformedResponseError(GenerationError):
    """The provider returned an unparseable response. Recoverable → refuse."""


class GenerationValidationError(GenerationError):
    """A completion failed grounding/citation validation. → refuse."""


class GenerationDisabledError(GenerationError):
    """Generation is disabled or unconfigured. Surfaced as 503 by the API."""
