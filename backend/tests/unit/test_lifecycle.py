"""Lifecycle transition rule tests (pure, no DB) — docs/04 §3.1."""

from __future__ import annotations

import pytest
from app.core.exceptions import IllegalTransitionError
from app.governance.lifecycle import (
    TERMINAL_STATES,
    ensure_transition_allowed,
    is_transition_allowed,
)
from app.models.enums import LifecycleStatus as LS

LEGAL = [
    (LS.DRAFT, LS.ACTIVE),
    (LS.ACTIVE, LS.SUPERSEDED),
    (LS.ACTIVE, LS.RETIRED),
]

ILLEGAL = [
    (LS.DRAFT, LS.SUPERSEDED),
    (LS.DRAFT, LS.RETIRED),
    (LS.ACTIVE, LS.DRAFT),
    (LS.ACTIVE, LS.ACTIVE),
    (LS.SUPERSEDED, LS.ACTIVE),
    (LS.SUPERSEDED, LS.RETIRED),
    (LS.SUPERSEDED, LS.DRAFT),
    (LS.RETIRED, LS.ACTIVE),  # retired can never become active (brief §12)
    (LS.RETIRED, LS.DRAFT),
    (LS.RETIRED, LS.SUPERSEDED),
]


@pytest.mark.parametrize(("src", "dst"), LEGAL)
def test_legal_transitions_allowed(src: LS, dst: LS) -> None:
    assert is_transition_allowed(src, dst)
    ensure_transition_allowed(src, dst)  # does not raise


@pytest.mark.parametrize(("src", "dst"), ILLEGAL)
def test_illegal_transitions_rejected(src: LS, dst: LS) -> None:
    assert not is_transition_allowed(src, dst)
    with pytest.raises(IllegalTransitionError):
        ensure_transition_allowed(src, dst)


def test_terminal_states() -> None:
    assert frozenset({LS.SUPERSEDED, LS.RETIRED}) == TERMINAL_STATES
    for terminal in TERMINAL_STATES:
        for target in LS:
            assert not is_transition_allowed(terminal, target)
