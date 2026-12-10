"""Authentication of consuming applications by OBLIX client API token."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.errors import ErrorCode, OblixError
from app.core.tokens import hash_token, parse_token
from app.db.base import utcnow
from app.db.models.client import Client
from app.db.models.token import ClientApiToken

logger = logging.getLogger("oblix.client_auth")

_LAST_USED_RESOLUTION = timedelta(seconds=60)
_BEARER_CHALLENGE = {"WWW-Authenticate": 'Bearer realm="oblix"'}


@dataclass(frozen=True)
class ClientContext:
    """Identity of the calling application. Derived only from the token, never the body."""

    client: Client
    token: ClientApiToken
    environment: str
    scopes: frozenset[str]

    @property
    def client_id(self) -> int:
        return self.client.id

    def has_scope(self, scope: str) -> bool:
        return scope in self.scopes


def _invalid(
    code: ErrorCode = ErrorCode.INVALID_CLIENT_TOKEN, message: str | None = None
) -> OblixError:
    return OblixError(
        code,
        message or "The client token is missing or invalid.",
        headers=_BEARER_CHALLENGE,
    )


def extract_bearer(authorization: str | None) -> str:
    if not authorization:
        raise _invalid()
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        raise _invalid()
    return value.strip()


def authenticate_client(db: Session, authorization: str | None) -> ClientContext:
    raw = extract_bearer(authorization)
    parsed = parse_token(raw)
    if parsed is None:
        raise _invalid()

    token = (
        db.query(ClientApiToken).filter(ClientApiToken.token_hash == hash_token(raw)).one_or_none()
    )
    if token is None or token.environment != parsed.environment:
        logger.info("client token rejected", extra={"reason": "unknown", "prefix": parsed.prefix})
        raise _invalid()

    ctx = _context(token)
    now = utcnow()
    if token.last_used_at is None or now - token.last_used_at >= _LAST_USED_RESOLUTION:
        token.last_used_at = now
        db.commit()
    return ctx


def authenticate_as_token(db: Session, token_id: str) -> ClientContext:
    """The admin Playground calling as one of a client's tokens, by id: OBLIX keeps no raw token.

    The caller has already authenticated the administrator and checked the permission. The token
    must be usable exactly as for a bearer call. last_used_at is left alone, so it keeps showing
    the consuming application's own use.
    """
    try:
        token = db.get(ClientApiToken, int(token_id))
    except ValueError:
        token = None
    if token is None:
        raise _invalid()
    return _context(token)


def _context(token: ClientApiToken) -> ClientContext:
    """Refuses a revoked or expired token, or one whose client is not active."""
    now = utcnow()
    if token.revoked_at is not None:
        raise _invalid(ErrorCode.TOKEN_REVOKED, "The client token has been revoked.")
    if token.expires_at is not None and token.expires_at <= now:
        raise _invalid(ErrorCode.TOKEN_EXPIRED, "The client token has expired.")

    client = token.client
    if not client.is_active:
        raise OblixError(ErrorCode.CLIENT_DISABLED, "This client is not active.")

    return ClientContext(
        client=client,
        token=token,
        environment=token.environment,
        scopes=frozenset(token.scopes or []),
    )


def require_scope_in(ctx: ClientContext, scope: str) -> None:
    if not ctx.has_scope(scope):
        raise OblixError(
            ErrorCode.INSUFFICIENT_SCOPE,
            "The client token does not allow this operation.",
            details={"required_scope": scope},
        )
