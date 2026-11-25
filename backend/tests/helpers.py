"""Test helpers shared across modules."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.core.tokens import generate_token, hash_token
from app.db.base import utcnow
from app.db.models.client import Client
from app.db.models.iam import AdminUser
from app.db.models.token import ClientApiToken
from app.services.admin_service import create_admin
from app.services.rbac_service import sync_rbac

PASSWORD = "Str0ng-Passw0rd!"


def make_admin(
    db: Session, email: str = "root@example.com", roles: list[str] | None = None
) -> AdminUser:
    sync_rbac(db)
    admin = create_admin(
        db,
        email=email,
        full_name=email.split("@")[0],
        password=PASSWORD,
        roles=roles or ["super_admin"],
    )
    db.commit()
    return admin


def login(client, email: str = "root@example.com", password: str = PASSWORD) -> str:
    """Logs in and returns the CSRF token. Cookies are kept by the client."""
    res = client.post("/api/v1/admin/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["csrf_token"]


def make_client(db: Session, code: str = "XCLIENT", status: str = "active") -> Client:
    client = Client(client_code=code, client_name=code.title(), status=status)
    db.add(client)
    db.commit()
    return client


def make_token(
    db: Session,
    client: Client,
    *,
    environment: str = "sandbox",
    scopes: list[str] | None = None,
    expires_at: datetime | None = None,
    revoked: bool = False,
) -> str:
    """Creates a token row and returns the raw bearer token."""
    gen = generate_token(environment)
    db.add(
        ClientApiToken(
            client_id=client.id,
            token_name="test",
            token_prefix=gen.prefix,
            token_hash=hash_token(gen.raw),
            environment=environment,
            scopes=scopes if scopes is not None else ["connections:read", "ops:availability"],
            expires_at=expires_at,
            revoked_at=utcnow() if revoked else None,
            created_at=utcnow(),
        )
    )
    db.commit()
    return gen.raw


def bearer(raw: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {raw}"}


def make_supplier(
    db: Session, code: str = "TBO", hosts: list[str] | None = None, ops: list[str] | None = None
):
    from app.db.models.supplier import Supplier, SupplierAllowedHost, SupplierCapability

    supplier = Supplier(
        supplier_code=code, supplier_name=code.title(), slug=code.lower(), status="active"
    )
    supplier.allowed_hosts = [
        SupplierAllowedHost(host=h) for h in (hosts or [f"api.{code.lower()}.test"])
    ]
    supplier.capabilities = [
        SupplierCapability(capability_code=op, is_supported=True)
        for op in (ops or ["availability"])
    ]
    db.add(supplier)
    db.commit()
    return supplier


def make_profile(
    db: Session,
    client,
    supplier,
    code: str = "MAIN",
    *,
    environment: str = "sandbox",
    status: str = "active",
    default: bool = True,
    priority: int = 100,
):
    from app.db.models.profile import SupplierApiProfile, default_key_for

    profile = SupplierApiProfile(
        client_id=client.id,
        supplier_id=supplier.id,
        profile_code=code,
        profile_name=code,
        environment=environment,
        status=status,
        priority=priority,
        default_key=default_key_for(client.id, supplier.id, environment) if default else None,
        timeout_seconds=5,
        retry_limit=1,
    )
    db.add(profile)
    db.commit()
    return profile


def set_credentials(db: Session, profile, values: dict[str, str]) -> None:
    from app.core.encryption import credential_aad, encrypt, get_keyring
    from app.db.models.credential import SupplierCredential

    ring = get_keyring()
    for key, value in values.items():
        db.add(
            SupplierCredential(
                profile_id=profile.id,
                credential_key=key,
                encrypted_value=encrypt(value, credential_aad(profile.id, key), ring),
                encryption_key_version=ring.active_version,
                credential_type="secret",
            )
        )
    db.commit()
