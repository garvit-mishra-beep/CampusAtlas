"""Context Assembly failure taxonomy.

Assembly is the last gate before generation, so its failure policy is strict:

* **Fail-closed** (`ContextAssemblyError`, `EvidenceValidationError`,
  `CitationIntegrityError`) — the package cannot be assembled without violating an
  integrity guarantee (governance lost, no valid evidence, citation dropped).
  Better to serve nothing than incomplete evidence (brief §22, rule #10). 500.

* **Client error** (`InvalidContextRequestError`) — 400.

An *empty* candidate set is NOT an error: it yields a valid `ContextPackage` with
`sufficient=False`, which Phase 8 turns into the fixed "not found" response
(docs/05 §5). Only *invalid* evidence fails closed.
"""

from __future__ import annotations


class ContextAssemblyError(Exception):
    """Assembly could not produce a valid context package. Fail closed."""

    status_code = 500


class EvidenceValidationError(ContextAssemblyError):
    """Evidence failed validation and nothing valid remained to assemble."""


class CitationIntegrityError(ContextAssemblyError):
    """A surviving block lost citation metadata during assembly (rule #4)."""


class InvalidContextRequestError(ContextAssemblyError):
    """The request was malformed."""

    status_code = 400
