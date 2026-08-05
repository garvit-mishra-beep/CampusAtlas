"""Evaluation-platform failure taxonomy."""

from __future__ import annotations


class EvaluationError(Exception):
    """Base class for evaluation failures."""

    status_code = 500


class DatasetError(EvaluationError):
    """A golden dataset is malformed, fails its checksum, or fails schema
    validation (dataset-poisoning guard, brief §23)."""

    status_code = 400


class GovernanceEvaluationFailure(EvaluationError):
    """A governance leak was detected during evaluation. Fails the run
    immediately (brief rule #5)."""


class BaselineNotFoundError(EvaluationError):
    """No baseline run exists to compare against (brief §15)."""

    status_code = 404
