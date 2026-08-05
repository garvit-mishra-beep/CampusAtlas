"""Build & runtime metadata (Phase 11 brief §19).

Reports the version, git SHA, and build time (injected as env vars at image build
time), plus process uptime — everything an operator needs to identify exactly what
is deployed. No secrets.
"""

from __future__ import annotations

import os
import platform
import time

from app import __version__

_START_MONOTONIC = time.monotonic()


def build_info() -> dict[str, str]:
    return {
        "version": __version__,
        "git_sha": os.environ.get("BUILD_SHA", "unknown"),
        "build_time": os.environ.get("BUILD_TIME", "unknown"),
        "python": platform.python_version(),
    }


def uptime_seconds() -> float:
    return round(time.monotonic() - _START_MONOTONIC, 3)
