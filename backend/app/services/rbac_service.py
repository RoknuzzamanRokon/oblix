"""Keeps roles and permissions in the database in sync with `app.core.permissions`."""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import PERMISSION_DESCRIPTIONS, ROLE_DEFINITIONS, Perm
from app.db.models.iam import Permission, Role


@dataclass
class RbacSyncResult:
    permissions_created: list[str] = field(default_factory=list)
    roles_created: list[str] = field(default_factory=list)
    roles_updated: list[str] = field(default_factory=list)


def sync_rbac(db: Session) -> RbacSyncResult:
    """Idempotent. Creates missing permissions/roles and sets built-in role grants.

    Unknown roles (custom ones added later) are left untouched.
    """
    result = RbacSyncResult()

    existing = {p.code: p for p in db.scalars(select(Permission))}
    for perm in Perm:
        description = PERMISSION_DESCRIPTIONS[perm]
        if perm.value not in existing:
            obj = Permission(code=perm.value, description=description)
            db.add(obj)
            existing[perm.value] = obj
            result.permissions_created.append(perm.value)
        elif existing[perm.value].description != description:
            existing[perm.value].description = description
    db.flush()

    roles = {r.name: r for r in db.scalars(select(Role))}
    for name, (description, perms) in ROLE_DEFINITIONS.items():
        role = roles.get(name)
        if role is None:
            role = Role(name=name, description=description)
            db.add(role)
            result.roles_created.append(name)
        wanted = sorted((existing[p.value] for p in perms), key=lambda p: p.code)
        current = {p.code for p in role.permissions}
        if current != {p.code for p in wanted} or role.description != description:
            role.description = description
            role.permissions = wanted
            if name not in result.roles_created:
                result.roles_updated.append(name)
    db.flush()
    return result
