"""Removes a connection's secrets from an error before it leaves OBLIX.

Supplier errors may carry a short excerpt of the supplier's own text
(details.supplier_message), and a few adapters put supplier text in the message. A
supplier can echo what it was sent, so every secret value of the connection (as sent,
URL-encoded or in any letter case) is masked, then the generic redaction runs. Long
opaque strings (hashes, signatures, base64 tokens) in the supplier excerpt are masked
too: OBLIX sends some secrets in a derived form (DOTW's MD5 password, signed headers).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from urllib.parse import quote, quote_plus

from app.core.errors import OblixError
from app.core.redaction import REDACTED, redact_text

MIN_SECRET_LENGTH = 4
_OPAQUE = re.compile(r"[A-Za-z0-9+/=]{32,}")


def _secret_pattern(secrets: Mapping[str, str]) -> re.Pattern[str] | None:
    forms: set[str] = set()
    for value in secrets.values():
        for form in (value, value.strip(), quote(value, safe=""), quote_plus(value)):
            if len(form) >= MIN_SECRET_LENGTH:
                forms.add(form)
    if not forms:
        return None
    alternatives = sorted(forms, key=len, reverse=True)  # longest first
    return re.compile("|".join(re.escape(form) for form in alternatives), re.IGNORECASE)


def _clean(text: str, pattern: re.Pattern[str] | None) -> str:
    if pattern is not None:
        text = pattern.sub(REDACTED, text)
    return redact_text(text)


def scrub_error(exc: OblixError, secrets: Mapping[str, str]) -> None:
    """Mask the connection's secrets in the error's message and text details, in place."""
    pattern = _secret_pattern(secrets)
    exc.message = _clean(exc.message, pattern)
    exc.args = (exc.message,)
    if not isinstance(exc.details, dict):
        return
    for key, value in exc.details.items():
        if isinstance(value, str):
            cleaned = _clean(value, pattern)
            if key == "supplier_message":
                cleaned = _OPAQUE.sub(REDACTED, cleaned)
            exc.details[key] = cleaned
