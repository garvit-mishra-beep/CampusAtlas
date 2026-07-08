"""Simple in-memory rate limiter for login endpoint.

Uses a sliding-window counter per IP. Not distributed — if multiple
backend replicas are deployed, switch to a Redis-backed implementation.
"""

import time
from collections import defaultdict
from typing import Tuple


class RateLimiter:
    """Sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 60) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> Tuple[bool, int]:
        """Check if *key* is allowed.

        Returns (allowed, retry_after_seconds).
        """
        now = time.time()
        window_start = now - self.window_seconds

        timestamps = self._attempts[key]
        # Prune expired entries
        self._attempts[key] = [t for t in timestamps if t > window_start]

        if len(self._attempts[key]) >= self.max_attempts:
            retry_after = int(self._attempts[key][0] + self.window_seconds - now)
            return False, max(retry_after, 1)

        self._attempts[key].append(now)
        return True, 0

    def get_remaining(self, key: str) -> int:
        """Return remaining attempts in the current window."""
        now = time.time()
        window_start = now - self.window_seconds
        timestamps = [t for t in self._attempts.get(key, []) if t > window_start]
        return max(0, self.max_attempts - len(timestamps))


login_limiter = RateLimiter(max_attempts=5, window_seconds=60)
