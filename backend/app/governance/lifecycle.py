"""Lifecycle transition rules — the single source of truth for what is legal.

docs/04 §3.1 defines the forward-only lifecycle:

    draft ──publish──▶ active ──replace──▶ superseded
                         │
                         └──retire──▶ retired

`superseded` and `retired` are terminal — there is no documented reactivation
transition, so restore/reactivation is intentionally impossible here (PRD §11).
Centralizing this (docs/03 §5) means the rule can be gotten wrong in exactly one
place, not several.
"""

from __future__ import annotations

from app.core.exceptions import IllegalTransitionError
from app.models.enums import LifecycleStatus

# Allowed target states for each source state.
_ALLOWED_TRANSITIONS: dict[LifecycleStatus, frozenset[LifecycleStatus]] = {
    LifecycleStatus.DRAFT: frozenset({LifecycleStatus.ACTIVE}),
    LifecycleStatus.ACTIVE: frozenset({LifecycleStatus.SUPERSEDED, LifecycleStatus.RETIRED}),
    LifecycleStatus.SUPERSEDED: frozenset(),
    LifecycleStatus.RETIRED: frozenset(),
}

TERMINAL_STATES: frozenset[LifecycleStatus] = frozenset(
    {LifecycleStatus.SUPERSEDED, LifecycleStatus.RETIRED}
)


def is_transition_allowed(current: LifecycleStatus, target: LifecycleStatus) -> bool:
    """Whether `current → target` is a legal lifecycle transition."""

    return target in _ALLOWED_TRANSITIONS[current]


def ensure_transition_allowed(current: LifecycleStatus, target: LifecycleStatus) -> None:
    """Raise `IllegalTransitionError` if `current → target` is not permitted."""

    if not is_transition_allowed(current, target):
        raise IllegalTransitionError(
            f"Illegal lifecycle transition: {current.value} → {target.value}."
        )
