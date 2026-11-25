"""Test helpers shared across modules."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models.iam import AdminUser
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
