"""Connection resolution: authenticated client + supplier + operation -> one
ResolvedConnection built only from that client's own profile."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.errors import ErrorCode, OblixError
from app.core.operations import SupplierOperation
from app.db.enums import ClientScope, ProfileStatus
from app.db.models.profile import SupplierApiProfile
from app.repositories.profile_repository import ProfileRepository
from app.repositories.supplier_repository import SupplierRepository
from app.services.client_auth_service import ClientContext, require_scope_in
from app.services.connection_config_service import ConnectionConfigService, require_contract
from app.services.credential_service import CredentialService
from app.services.profile_service import CLIENT_USABLE, choose_profile
from app.supplier_adapters.base.adapter import SupplierAdapter
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.registry import get_adapter

ADMIN_TEST_USABLE = frozenset({ProfileStatus.ACTIVE.value, ProfileStatus.TESTING.value})


@dataclass(frozen=True)
class Resolution:
    connection: ResolvedConnection
    adapter: SupplierAdapter
    profile: SupplierApiProfile


class ConnectionResolver:
    def __init__(self, db: Session) -> None:
        self.db = db

    def resolve_for_client(
        self, ctx: ClientContext, supplier_slug: str, operation: SupplierOperation
    ) -> Resolution:
        # 1. Scope from the token.
        require_scope_in(ctx, ClientScope.for_operation(operation.value).value)
        # 2. Supplier must exist and be enabled.
        supplier = SupplierRepository(self.db).get_by_slug(supplier_slug.lower())
        if supplier is None:
            raise OblixError(ErrorCode.SUPPLIER_NOT_FOUND, "Supplier is not registered.")
        if not supplier.is_active:
            raise OblixError(ErrorCode.SUPPLIER_DISABLED, "This supplier is currently disabled.")
        # 3. Only THIS client's profiles, in the token's environment.
        candidates = ProfileRepository(self.db).candidates(
            client_id=ctx.client_id, supplier_id=supplier.id, environment=ctx.environment
        )
        profile = choose_profile(candidates, allowed_statuses=CLIENT_USABLE)
        return self._build(profile, operation)

    def resolve_profile(
        self, profile: SupplierApiProfile, operation: SupplierOperation | None
    ) -> Resolution:
        """Admin path (connection tests): a specific profile, active or testing."""
        if profile.status not in ADMIN_TEST_USABLE:
            raise OblixError(
                ErrorCode.SUPPLIER_CONNECTION_DISABLED, "This connection profile is disabled."
            )
        return self._build(profile, operation)

    def _build(
        self, profile: SupplierApiProfile, operation: SupplierOperation | None
    ) -> Resolution:
        supplier = profile.supplier
        contract = require_contract(profile)
        adapter = get_adapter(supplier.slug)
        assert adapter is not None  # require_contract guarantees registration
        if operation is not None and not (
            contract.supports(operation) and supplier.supports(operation.value)
        ):
            raise OblixError(
                ErrorCode.OPERATION_NOT_SUPPORTED,
                f"Operation '{operation.value}' is not available for this supplier.",
            )

        config = ConnectionConfigService(self.db)
        endpoints = config.effective_endpoints(profile)
        auth_type, auth_config, token_endpoint, _ = config.effective_auth(profile, contract)
        missing_settings = contract.missing_settings(auth_config)
        if missing_settings:
            raise OblixError(
                ErrorCode.CREDENTIAL_CONFIGURATION_ERROR,
                "Supplier connection is missing required authentication settings: "
                f"{', '.join(missing_settings)}.",
            )
        if token_endpoint:
            auth_config = {**auth_config, "token_endpoint": token_endpoint}
        secrets = CredentialService(self.db).load_secrets(
            profile, contract.required_credential_keys(auth_type)
        )
        connection = ResolvedConnection(
            client_id=profile.client_id,
            client_code=profile.client.client_code,
            profile_id=profile.id,
            profile_code=profile.profile_code,
            supplier_slug=supplier.slug,
            environment=profile.environment,
            base_url=profile.base_url or "",
            allowed_hosts=tuple(h.host for h in supplier.allowed_hosts),
            endpoints={k: e.endpoint for k, e in endpoints.items()},
            auth_type=auth_type,
            auth_config=auth_config,
            secrets=secrets,
            timeout_seconds=profile.timeout_seconds,
            retry_limit=profile.retry_limit,
        )
        return Resolution(connection=connection, adapter=adapter, profile=profile)
