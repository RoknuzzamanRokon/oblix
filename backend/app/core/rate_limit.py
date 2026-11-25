"""Small in-memory sliding-window rate limiter.

Suitable for a single backend instance. Replace with Redis/Valkey before running
multiple instances.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    def __init__(self, max_events: int, window_seconds: float) -> None:
        self.max_events = max_events
        self.window = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str) -> float | None:
        """Record an event. Returns None if allowed, else seconds until retry."""
        now = time.monotonic()
        with self._lock:
            events = self._events[key]
            while events and now - events[0] >= self.window:
                events.popleft()
            if len(events) >= self.max_events:
                return max(0.0, self.window - (now - events[0]))
            events.append(now)
            if len(self._events) > 10_000:  # bound memory
                self._purge(now)
            return None

    def reset(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)

    def _purge(self, now: float) -> None:
        stale = [k for k, v in self._events.items() if not v or now - v[-1] >= self.window]
        for k in stale:
            del self._events[k]
