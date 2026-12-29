"""Audit recording. `record()` joins the caller's transaction, so the audit row and the
change it describes are committed (or rolled back) together."""

from __future__ import annotations

import json
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy.orm import Session

from app.core.context import get_request_id
from app.core.redaction import redact
from app.db.models.audit import AuditLog

if TYPE_CHECKING:
    from app.services.auth_service import AdminContext

MAX_METADATA_BYTES = 4000


class AuditAction(StrEnum):
    ADMIN_LOGIN_SUCCEEDED = "admin.login.succeeded"
    ADMIN_LOGIN_FAILED = "admin.login.failed"
    ADMIN_LOGOUT = "admin.logout"
    CLIENT_CREATED = "client.created"
    CLIENT_UPDATED = "client.updated"
    CLIENT_STATUS_CHANGED = "client.status_changed"
    CLIENT_DELETED = "client.deleted"
    SUPPLIER_CREATED = "supplier.created"
    SUPPLIER_UPDATED = "supplier.updated"
    SUPPLIER_STATUS_CHANGED = "supplier.status_changed"
    SUPPLIER_CAPABILITIES_UPDATED = "supplier.capabilities_updated"
    SUPPLIER_ALLOWED_HOSTS_UPDATED = "supplier.allowed_hosts_updated"
    SUPPLIER_DELETED = "supplier.deleted"
    TOKEN_CREATED = "token.created"
    TOKEN_REVOKED = "token.revoked"
    TOKEN_ROTATED = "token.rotated"
    TOKEN_USED_BY_ADMIN = "token.used_by_admin"
    PROFILE_CREATED = "profile.created"
    PROFILE_UPDATED = "profile.updated"
    PROFILE_STATUS_CHANGED = "profile.status_changed"
    PROFILE_DEFAULT_SET = "profile.default_set"
    PROFILE_BASE_URL_CHANGED = "profile.base_url_changed"
    ENDPOINTS_UPDATED = "endpoint.updated"
    AUTH_CONFIG_UPDATED = "auth_config.updated"
    CREDENTIALS_UPDATED = "credential.updated"
    CREDENTIALS_DELETED = "credential.deleted"
    CREDENTIALS_REENCRYPTED = "credential.reencrypted"
    CONNECTION_TESTED = "connection.tested"


def sanitize_metadata(metadata: dict[str, Any] | None) -> dict[str, Any] | None:
    """Redact secret-looking keys/values and cap the size."""
    if not metadata:
        return None
    clean = redact(metadata)
    assert isinstance(clean, dict)
    encoded = json.dumps(clean, default=str)
    if len(encoded) > MAX_METADATA_BYTES:
        return {"truncated": True, "keys": sorted(clean.keys())[:50]}
    result: dict[str, Any] = json.loads(encoded)
    return result


def record(
    db: Session,
    action: AuditAction | str,
    *,
    actor: AdminContext | None = None,
    actor_type: str | None = None,
    actor_admin_id: int | None = None,
    actor_label: str | None = None,
    client_id: int | None = None,
    resource_type: str | None = None,
    resource_id: str | int | None = None,
    ip_address: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    if actor is not None:
        actor_type = actor_type or "admin"
        actor_admin_id = actor_admin_id or actor.admin.id
        actor_label = actor_label or actor.admin.email
        ip_address = ip_address or actor.ip_address
    entry = AuditLog(
        actor_type=actor_type or "system",
        actor_admin_id=actor_admin_id,
        actor_label=(actor_label or None) and str(actor_label)[:255],
        client_id=client_id,
        action=str(action),
        resource_type=resource_type,
        resource_id=None if resource_id is None else str(resource_id)[:100],
        ip_address=ip_address,
        request_id=get_request_id(),
        safe_metadata=sanitize_metadata(metadata),
    )
    db.add(entry)
    return entry
