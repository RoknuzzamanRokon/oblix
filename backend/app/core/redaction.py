"""Secret redaction helpers shared by logging, errors and audit metadata.

Anything that may end up in a log line, an error message or audit metadata must pass
through these helpers first.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

REDACTED = "***REDACTED***"

# Keys whose values are always secret (compared case-insensitively, substring match).
SENSITIVE_KEY_PARTS: tuple[str, ...] = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "session",
    "credential",
    "private_key",
    "encryption_key",
    "pepper",
    "signature",
)

# Patterns that look like secrets inside free text.
_TEXT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]+"),
    # Full OBLIX client tokens: keep the identifying prefix, drop the secret part.
    re.compile(r"\b(oblix_(?:sandbox|production)_[a-z0-9]{8})_[A-Za-z0-9_-]{16,}"),
    re.compile(
        r"(?i)\b(password|passwd|secret|token|api[_-]?key|client_secret|access_token)"
        r"(\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|[^\s&,;]+)"
    ),
)


def is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(part in lowered for part in SENSITIVE_KEY_PARTS)


def redact_text(text: str) -> str:
    """Mask secret-looking substrings in free text."""
    result = _TEXT_PATTERNS[0].sub(lambda m: f"{m.group(1)} {REDACTED}", text)
    result = _TEXT_PATTERNS[1].sub(lambda m: f"{m.group(1)}_{REDACTED}", result)
    result = _TEXT_PATTERNS[2].sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}", result)
    return result


def redact(value: Any, *, _depth: int = 0) -> Any:
    """Recursively redact a value (dicts, lists, strings)."""
    if _depth > 10:
        return REDACTED
    if isinstance(value, Mapping):
        return {
            str(k): (REDACTED if is_sensitive_key(str(k)) else redact(v, _depth=_depth + 1))
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple, set)):
        return [redact(v, _depth=_depth + 1) for v in value]
    if isinstance(value, str):
        return redact_text(value)
    return value
