"""Canonical RBAC catalogue. `sync_rbac()` makes the database match this file."""

from __future__ import annotations

from enum import StrEnum


class Perm(StrEnum):
    DASHBOARD_READ = "dashboard.read"
    ADMINS_READ = "admins.read"
    ADMINS_WRITE = "admins.write"
    CLIENTS_READ = "clients.read"
    CLIENTS_WRITE = "clients.write"
    CLIENTS_DELETE = "clients.delete"
    SUPPLIERS_READ = "suppliers.read"
    SUPPLIERS_WRITE = "suppliers.write"
    SUPPLIERS_DELETE = "suppliers.delete"
    PROFILES_READ = "profiles.read"
    PROFILES_WRITE = "profiles.write"
    CREDENTIALS_READ = "credentials.read"
    CREDENTIALS_WRITE = "credentials.write"
    CREDENTIALS_REVEAL = "credentials.reveal"
    TOKENS_READ = "tokens.read"
    TOKENS_WRITE = "tokens.write"
    CONNECTIONS_TEST = "connections.test"
    AUDIT_READ = "audit.read"


PERMISSION_DESCRIPTIONS: dict[Perm, str] = {
    Perm.DASHBOARD_READ: "View dashboard summary",
    Perm.ADMINS_READ: "View administrators and roles",
    Perm.ADMINS_WRITE: "Create, update and disable administrators",
    Perm.CLIENTS_READ: "View clients",
    Perm.CLIENTS_WRITE: "Create and update clients",
    Perm.CLIENTS_DELETE: "Delete disabled clients with all their data (super admin only)",
    Perm.SUPPLIERS_READ: "View suppliers and capabilities",
    Perm.SUPPLIERS_WRITE: "Create and update suppliers",
    Perm.SUPPLIERS_DELETE: "Delete suppliers that have no connections (super admin only)",
    Perm.PROFILES_READ: "View connection profiles, endpoints and auth config",
    Perm.PROFILES_WRITE: "Create and update connection profiles, endpoints and auth config",
    Perm.CREDENTIALS_READ: "View credential names and masked status",
    Perm.CREDENTIALS_WRITE: "Set or replace supplier credentials",
    Perm.CREDENTIALS_REVEAL: "Reveal stored secrets (reserved; not exposed in MVP)",
    Perm.TOKENS_READ: "View client API token metadata",
    Perm.TOKENS_WRITE: "Create, revoke and rotate client API tokens",
    Perm.CONNECTIONS_TEST: "Run connection tests",
    Perm.AUDIT_READ: "View audit logs",
}

_READ = {p for p in Perm if p.value.endswith(".read")}

ROLE_DEFINITIONS: dict[str, tuple[str, set[Perm]]] = {
    "super_admin": ("Full access", set(Perm)),
    "admin": (
        "Manage everything except administrators, secret reveal and client/supplier deletion",
        set(Perm)
        - {
            Perm.ADMINS_WRITE,
            Perm.CREDENTIALS_REVEAL,
            Perm.CLIENTS_DELETE,
            Perm.SUPPLIERS_DELETE,
        },
    ),
    "operator": (
        "Operate connections: profiles, credentials, tests",
        (_READ - {Perm.ADMINS_READ, Perm.AUDIT_READ})
        | {Perm.PROFILES_WRITE, Perm.CREDENTIALS_WRITE, Perm.CONNECTIONS_TEST},
    ),
    "read_only": ("Read-only access", _READ - {Perm.ADMINS_READ, Perm.AUDIT_READ}),
}
