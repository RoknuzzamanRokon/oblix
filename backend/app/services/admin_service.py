"""Administrator management."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.core.errors import ErrorCode, OblixError
from app.core.security import hash_password, validate_password_strength
from app.db.enums import AdminStatus
from app.db.models.iam import AdminUser
from app.repositories.admin_repository import AdminRepository


def normalize_email(email: str) -> str:
    return email.strip().lower()


def create_admin(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    roles: Iterable[str],
) -> AdminUser:
    repo = AdminRepository(db)
    email = normalize_email(email)
    if "@" not in email or len(email) > 255:
        raise OblixError(ErrorCode.VALIDATION_ERROR, "A valid email address is required.")
    if not full_name.strip():
        raise OblixError(ErrorCode.VALIDATION_ERROR, "Full name is required.")
    problems = validate_password_strength(password)
    if problems:
        raise OblixError(ErrorCode.VALIDATION_ERROR, " ".join(problems))
    if repo.get_by_email(email) is not None:
        raise OblixError(ErrorCode.CONFLICT, "An administrator with this email already exists.")

    role_objs = []
    for name in roles:
        role = repo.get_role(name)
        if role is None:
            raise OblixError(ErrorCode.VALIDATION_ERROR, f"Unknown role: {name}")
        role_objs.append(role)
    if not role_objs:
        raise OblixError(ErrorCode.VALIDATION_ERROR, "At least one role is required.")

    admin = AdminUser(
        email=email,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        status=AdminStatus.ACTIVE.value,
        failed_login_count=0,
    )
    admin.roles = role_objs
    return repo.add(admin)
