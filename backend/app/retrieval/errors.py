"""Retrieval errors.

`RetrievalError` maps to HTTP 503 (retrieval is a dependency-heavy operation);
governance failures are a distinct, non-degradable class — the system fails
closed rather than return ungoverned evidence.
"""

from __future__ import annotations

from app.core.exceptions import AppError


class RetrievalError(AppError):
    """A retrieval operation could not complete."""

    code = "retrieval_error"
    status_code = 503


class DenseRetrievalError(RetrievalError):
    code = "dense_retrieval_error"


class SparseRetrievalError(RetrievalError):
    code = "sparse_retrieval_error"


class RetrievalTimeoutError(RetrievalError):
    code = "retrieval_timeout"


class BothLegsFailedError(RetrievalError):
    """Neither the dense nor the sparse leg produced results (brief §20). Only
    then does retrieval fail — a single failed leg degrades gracefully."""

    code = "retrieval_unavailable"


class GovernanceViolationError(AppError):
    """A candidate failed the governance re-check. This is never recovered from
    by degrading — retrieval fails closed (Governance First)."""

    code = "governance_violation"
    status_code = 500


class InvalidRetrievalRequestError(AppError):
    """The request is missing a mandatory field (e.g. institution_id, which
    governance isolation requires — brief §4)."""

    code = "invalid_retrieval_request"
    status_code = 400
