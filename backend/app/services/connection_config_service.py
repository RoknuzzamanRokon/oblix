"""Endpoint overrides, auth configuration and readiness checks for connection profiles."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connection_manager.endpoint_loader import (
    EffectiveEndpoint,
    build_endpoints,
    check_base_url,
    validate_path,
)
from app.core.config import get_settings
from app.core.errors import ErrorCode, OblixError
from app.core.redaction import is_sensitive_key
from app.core.url_safety import UnsafeUrlError, validate_base_url
from app.db.models.connection_config import SupplierAuthConfig, SupplierEndpointConfig
from app.db.models.profile import SupplierApiProfile
from app.repositories.credential_repository import CredentialRepository
from app.schemas.adapter import AuthSettingOut
from app.schemas.connection_config import (
    AuthConfigIn,
    AuthConfigOut,
    ConfigReport,
    EffectiveEndpointOut,
    EndpointOverrideIn,
    EndpointOverrideOut,
    EndpointsOut,
)
from app.services import audit_service
from app.services.audit_service import AuditAction
from app.services.auth_service import AdminContext
from app.supplier_adapters.base.auth import invalidate_cached_tokens
from app.supplier_adapters.base.contract import AdapterContract, AuthType
from app.supplier_adapters.registry import get_contract

# Non-secret auth_config keys understood by the built-in strategies.
GENERIC_AUTH_KEYS: dict[AuthType, tuple[str, ...]] = {
    AuthType.NONE: (),
    AuthType.BASIC: (),
    AuthType.API_KEY: ("header_name", "query_param", "value_prefix"),
    AuthType.BEARER: (),
    AuthType.OAUTH2_CLIENT_CREDENTIALS: ("scope", "audience"),
    AuthType.CUSTOM: (),
}


def _invalid(message: str) -> OblixError:
    return OblixError(ErrorCode.VALIDATION_ERROR, message)


def checked_auth_config(
    contract: AdapterContract, auth_type: AuthType, auth_config: Mapping[str, Any]
) -> dict[str, Any]:
    """The auth_config to store, or a validation error: only keys the adapter or the auth
    type understands, no secrets, each described setting in its format, and every
    required setting set. Blank values are dropped (not set)."""
    if auth_type not in contract.auth_types:
        raise _invalid(
            f"Auth type '{auth_type}' is not supported by this supplier adapter. "
            f"Allowed: {', '.join(a.value for a in contract.auth_types)}."
        )
    allowed = set(GENERIC_AUTH_KEYS.get(auth_type, ())) | set(contract.config_keys)
    unknown = sorted(set(auth_config) - allowed)
    if unknown:
        raise _invalid(f"Unknown auth_config keys: {', '.join(unknown)}.")
    sensitive = sorted(k for k in auth_config if is_sensitive_key(k))
    if sensitive:
        raise _invalid("Secrets must be stored as credentials, not in auth_config.")
    cleaned: dict[str, Any] = {}
    for key, value in auth_config.items():
        if isinstance(value, str):
            value = value.strip()
            if not value:
                continue
            if len(value) > 500:
                raise _invalid(f"auth_config value for '{key}' is too long.")
        cleaned[key] = value
    for setting in contract.auth_settings:
        value = cleaned.get(setting.key)
        if value is None:
            continue
        choices = [c.value for c in setting.choices]
        if choices and str(value) not in choices:
            raise _invalid(
                f"{setting.label} ('{setting.key}') must be one of: {', '.join(choices)}."
            )
        if setting.pattern is not None and not re.fullmatch(setting.pattern, str(value)):
            raise _invalid(f"{setting.label} ('{setting.key}') is not valid. {setting.description}")
    missing = [s for s in contract.auth_settings if s.key in contract.missing_settings(cleaned)]
    if missing:
        raise _invalid(
            "Required authentication settings are missing: "
            + ", ".join(f"{s.label} ('{s.key}')" for s in missing)
            + "."
        )
    return cleaned


def require_contract(profile: SupplierApiProfile) -> AdapterContract:
    contract = get_contract(profile.supplier.slug)
    if contract is None:
        raise OblixError(
            ErrorCode.ENDPOINT_CONFIGURATION_ERROR,
            f"No adapter is installed for supplier '{profile.supplier.slug}'.",
        )
    return contract


class ConnectionConfigService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # --- data access ---------------------------------------------------------------
    def overrides(self, profile_id: int) -> list[SupplierEndpointConfig]:
        return list(
            self.db.scalars(
                select(SupplierEndpointConfig)
                .where(SupplierEndpointConfig.profile_id == profile_id)
                .order_by(SupplierEndpointConfig.endpoint_key)
            )
        )

    def auth_row(self, profile_id: int) -> SupplierAuthConfig | None:
        return self.db.scalar(
            select(SupplierAuthConfig).where(SupplierAuthConfig.profile_id == profile_id)
        )

    # --- base URL --------------------------------------------------------------------
    def validate_base_url(self, profile: SupplierApiProfile, url: str | None) -> str | None:
        if url is None or not url.strip():
            return None
        try:
            return check_base_url(url, profile)
        except UnsafeUrlError as exc:
            raise _invalid(str(exc)) from exc

    # --- endpoints -------------------------------------------------------------------
    def effective_endpoints(self, profile: SupplierApiProfile) -> dict[str, EffectiveEndpoint]:
        return build_endpoints(profile, require_contract(profile), self.overrides(profile.id))

    def endpoints_view(self, profile: SupplierApiProfile) -> EndpointsOut:
        overrides = self.overrides(profile.id)
        error: str | None = None
        endpoints: list[EffectiveEndpointOut] = []
        try:
            effective = build_endpoints(profile, require_contract(profile), overrides)
            endpoints = [
                EffectiveEndpointOut(
                    endpoint_key=key,
                    url=e.endpoint.url,
                    http_method=e.endpoint.http_method,
                    content_type=e.endpoint.content_type,
                    source=e.source,
                    extra_config=e.endpoint.extra,
                )
                for key, e in effective.items()
            ]
        except OblixError as exc:
            error = exc.message
        return EndpointsOut(
            profile_id=profile.id,
            base_url=profile.base_url,
            endpoints=endpoints,
            overrides=[
                EndpointOverrideOut(
                    endpoint_key=o.endpoint_key,
                    base_url=o.base_url,
                    path=o.path,
                    http_method=o.http_method,
                    content_type=o.content_type,
                    extra_config=o.extra_config,
                )
                for o in overrides
            ],
            error=error,
        )

    def replace_endpoints(
        self, profile: SupplierApiProfile, items: list[EndpointOverrideIn], actor: AdminContext
    ) -> None:
        keys = [i.endpoint_key for i in items]
        if len(set(keys)) != len(keys):
            raise _invalid("Duplicate endpoint keys.")
        rows: list[SupplierEndpointConfig] = []
        for item in items:
            base = self.validate_base_url(profile, item.base_url)
            path: str | None = None
            if item.path is not None:
                try:
                    path = validate_path(item.path)
                except UnsafeUrlError as exc:
                    raise _invalid(f"{item.endpoint_key}: {exc}") from exc
            extra = item.extra_config or {}
            bad = [k for k in extra if is_sensitive_key(k)]
            if bad:
                raise _invalid(
                    "extra_config must not contain secrets; store them as credentials "
                    f"(rejected keys: {', '.join(sorted(bad))})."
                )
            rows.append(
                SupplierEndpointConfig(
                    profile_id=profile.id,
                    endpoint_key=item.endpoint_key,
                    base_url=base,
                    path=path,
                    http_method=item.http_method,
                    content_type=item.content_type,
                    extra_config=extra or None,
                )
            )
        for old in self.overrides(profile.id):
            self.db.delete(old)
        self.db.flush()
        self.db.add_all(rows)
        self.db.flush()
        # Make sure the combination is buildable before committing.
        if get_contract(profile.supplier.slug) is not None:
            build_endpoints(profile, require_contract(profile), rows)
        audit_service.record(
            self.db,
            AuditAction.ENDPOINTS_UPDATED,
            actor=actor,
            client_id=profile.client_id,
            resource_type="profile",
            resource_id=profile.id,
            metadata={"endpoint_keys": sorted(keys)},
        )
        self.db.commit()

    # --- auth --------------------------------------------------------------------------
    def effective_auth(
        self, profile: SupplierApiProfile, contract: AdapterContract
    ) -> tuple[str, dict[str, Any], str | None, bool]:
        row = self.auth_row(profile.id)
        if row is None:
            return contract.default_auth_type.value, {}, None, False
        return row.auth_type, dict(row.auth_config or {}), row.token_endpoint, True

    def auth_view(self, profile: SupplierApiProfile) -> AuthConfigOut:
        contract = require_contract(profile)
        auth_type, cfg, token_endpoint, configured = self.effective_auth(profile, contract)
        return AuthConfigOut(
            profile_id=profile.id,
            auth_type=auth_type,
            auth_config=cfg,
            token_endpoint=token_endpoint,
            configured=configured,
            allowed_auth_types=[a.value for a in contract.auth_types],
            allowed_config_keys=sorted(
                set(GENERIC_AUTH_KEYS.get(AuthType(auth_type), ())) | set(contract.config_keys)
            ),
            required_credentials=list(contract.required_credential_keys(auth_type)),
            settings=[AuthSettingOut.from_setting(s) for s in contract.auth_settings],
        )

    def set_auth(
        self, profile: SupplierApiProfile, data: AuthConfigIn, actor: AdminContext
    ) -> None:
        contract = require_contract(profile)
        auth_config = checked_auth_config(contract, data.auth_type, data.auth_config)

        token_endpoint: str | None = None
        if data.auth_type == AuthType.OAUTH2_CLIENT_CREDENTIALS:
            if not data.token_endpoint:
                raise _invalid("token_endpoint is required for OAuth2 client credentials.")
            try:
                token_endpoint = validate_base_url(
                    data.token_endpoint,
                    [h.host for h in profile.supplier.allowed_hosts],
                    allow_loopback=not get_settings().is_production,
                )
            except UnsafeUrlError as exc:
                raise _invalid(f"token_endpoint: {exc}") from exc
        elif data.token_endpoint:
            raise _invalid("token_endpoint is only used with OAuth2 client credentials.")

        row = self.auth_row(profile.id)
        if row is None:
            row = SupplierAuthConfig(profile_id=profile.id)
            self.db.add(row)
        row.auth_type = data.auth_type.value
        row.auth_config = auth_config or None
        row.token_endpoint = token_endpoint
        audit_service.record(
            self.db,
            AuditAction.AUTH_CONFIG_UPDATED,
            actor=actor,
            client_id=profile.client_id,
            resource_type="profile",
            resource_id=profile.id,
            metadata={"auth_type": row.auth_type, "config_keys": sorted(auth_config)},
        )
        self.db.commit()
        invalidate_cached_tokens(profile.id)

    # --- readiness -----------------------------------------------------------------------
    def report(self, profile: SupplierApiProfile) -> ConfigReport:
        problems: list[str] = []
        contract = get_contract(profile.supplier.slug)
        if contract is None:
            return ConfigReport(
                profile_id=profile.id,
                ready=False,
                adapter_available=False,
                auth_type=None,
                base_url=profile.base_url,
                required_credentials=[],
                missing_credentials=[],
                supported_operations=[],
                problems=[f"No adapter is installed for supplier '{profile.supplier.slug}'."],
            )
        auth_type, auth_config, token_endpoint, _ = self.effective_auth(profile, contract)
        required = list(contract.required_credential_keys(auth_type))
        present = {c.credential_key for c in CredentialRepository(self.db).for_profile(profile.id)}
        missing = [k for k in required if k not in present]
        if missing:
            problems.append(f"Missing credentials: {', '.join(missing)}.")
        missing_settings = contract.missing_settings(auth_config)
        if missing_settings:
            problems.append(
                f"Missing authentication settings: {', '.join(missing_settings)} "
                "(connection > Supplier authentication)."
            )
        if not profile.base_url:
            problems.append("Base URL is not set.")
        else:
            try:
                build_endpoints(profile, contract, self.overrides(profile.id))
            except OblixError as exc:
                problems.append(exc.message)
        if auth_type == AuthType.OAUTH2_CLIENT_CREDENTIALS and not token_endpoint:
            problems.append("OAuth2 token endpoint is not set.")
        if not profile.supplier.is_active:
            problems.append("Supplier is disabled.")
        if not profile.client.is_active:
            problems.append("Client is not active.")
        supported = [op.value for op in contract.operations if profile.supplier.supports(op.value)]
        if not supported:
            problems.append(
                "No operation is enabled in both the adapter and supplier capabilities."
            )
        return ConfigReport(
            profile_id=profile.id,
            ready=not problems,
            adapter_available=True,
            auth_type=auth_type,
            base_url=profile.base_url,
            required_credentials=required,
            missing_credentials=missing,
            supported_operations=supported,
            problems=problems,
        )
