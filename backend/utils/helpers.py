"""
Shared utility functions for the inspection backend.
"""

import time
from datetime import datetime, timezone


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def timestamp_str() -> str:
    """Return a filesystem-safe timestamp string."""
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


class RateLimiter:
    """Simple per-key cooldown tracker for evidence deduplication."""

    def __init__(self, cooldown: float = 5.0):
        self._cooldown = cooldown
        self._last: dict[str, float] = {}

    def allow(self, key: str) -> bool:
        now = time.time()
        last = self._last.get(key, 0.0)
        if now - last >= self._cooldown:
            self._last[key] = now
            return True
        return False

    def reset(self, key: str | None = None):
        if key is None:
            self._last.clear()
        else:
            self._last.pop(key, None)
