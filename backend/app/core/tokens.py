"""Client API token format, generation and hashing.

Format:  oblix_<environment>_<prefix>_<secret>
  environment  sandbox | production
  prefix       8 chars [a-z0-9], stored in clear for identification
  secret       43 chars base64url (256 bits)

Stored: HMAC-SHA256(pepper, full token) as hex. The raw token is shown once.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import string
from dataclasses import dataclass

from app.core.config import get_settings
from app.core.errors import ErrorCode, OblixError

TOKEN_PREFIX = "oblix"
_PREFIX_ALPHABET = string.ascii_lowercase + string.digits
_TOKEN_RE = re.compile(r"^oblix_(sandbox|production)_([a-z0-9]{8})_([A-Za-z0-9_-]{43})$")


@dataclass(frozen=True)
class GeneratedToken:
    raw: str
    prefix: str
    environment: str

    @property
    def display_prefix(self) -> str:
        return f"{TOKEN_PREFIX}_{self.environment}_{self.prefix}"


@dataclass(frozen=True)
class ParsedToken:
    environment: str
    prefix: str


def _pepper() -> bytes:
    pepper = get_settings().token_pepper
    if pepper is None or len(pepper.get_secret_value()) < 32:
        raise OblixError(
            ErrorCode.INTERNAL_ERROR,
            "Server token configuration is missing.",
        )
    return pepper.get_secret_value().encode("utf-8")


def generate_token(environment: str) -> GeneratedToken:
    prefix = "".join(secrets.choice(_PREFIX_ALPHABET) for _ in range(8))
    secret = secrets.token_urlsafe(32)
    return GeneratedToken(
        raw=f"{TOKEN_PREFIX}_{environment}_{prefix}_{secret}",
        prefix=prefix,
        environment=environment,
    )


def parse_token(raw: str) -> ParsedToken | None:
    match = _TOKEN_RE.match(raw)
    if not match:
        return None
    return ParsedToken(environment=match.group(1), prefix=match.group(2))


def hash_token(raw: str) -> str:
    return hmac.new(_pepper(), raw.encode("utf-8"), hashlib.sha256).hexdigest()


def tokens_configured() -> bool:
    pepper = get_settings().token_pepper
    return pepper is not None and len(pepper.get_secret_value()) >= 32
