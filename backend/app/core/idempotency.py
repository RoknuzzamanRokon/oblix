"""In-memory idempotency store for non-idempotent client operations (booking, cancel).

Single-instance only; move to the database or Redis before running several instances.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import dataclass
from typing import Any

from app.core.errors import ErrorCode, OblixError

TTL_SECONDS = 24 * 3600
MAX_ENTRIES = 10_000


@dataclass
class _Entry:
    body_hash: str
    created: float
    response: dict[str, Any] | None = None  # None while in progress


def body_fingerprint(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


class IdempotencyStore:
    def __init__(self) -> None:
        self._entries: dict[str, _Entry] = {}
        self._lock = threading.Lock()

    def begin(self, key: str, body_hash: str) -> dict[str, Any] | None:
        """Returns a stored response to replay, or None if the caller should proceed."""
        now = time.monotonic()
        with self._lock:
            self._purge(now)
            entry = self._entries.get(key)
            if entry is None:
                self._entries[key] = _Entry(body_hash=body_hash, created=now)
                return None
            if entry.body_hash != body_hash:
                raise OblixError(
                    ErrorCode.CONFLICT,
                    "This Idempotency-Key was already used with a different request body.",
                )
            if entry.response is None:
                raise OblixError(
                    ErrorCode.CONFLICT, "A request with this Idempotency-Key is still in progress."
                )
            return entry.response

    def complete(self, key: str, response: dict[str, Any]) -> None:
        with self._lock:
            entry = self._entries.get(key)
            if entry is not None:
                entry.response = response

    def abandon(self, key: str) -> None:
        """Failed attempts are not stored, so the client may retry with the same key."""
        with self._lock:
            entry = self._entries.get(key)
            if entry is not None and entry.response is None:
                del self._entries[key]

    def _purge(self, now: float) -> None:
        expired = [k for k, e in self._entries.items() if now - e.created > TTL_SECONDS]
        for k in expired:
            del self._entries[k]
        while len(self._entries) > MAX_ENTRIES:
            del self._entries[next(iter(self._entries))]
