"""OBLIX management CLI.

python -m app.cli sync-rbac
python -m app.cli create-admin --email you@example.com --name "Your Name" [--role super_admin]
python -m app.cli create-admin ... --password-stdin   < password.txt
python -m app.cli prune-request-logs --days 30
"""

from __future__ import annotations

import argparse
import getpass
import sys

from app.core.errors import OblixError
from app.core.permissions import ROLE_DEFINITIONS
from app.db.session import get_sessionmaker
from app.services.admin_service import create_admin
from app.services.rbac_service import sync_rbac


def _cmd_sync_rbac(_: argparse.Namespace) -> int:
    with get_sessionmaker()() as db:
        result = sync_rbac(db)
        db.commit()
    created = ", ".join(result.roles_created) or "-"
    updated = ", ".join(result.roles_updated) or "-"
    print(
        f"RBAC synced. permissions created: {len(result.permissions_created)}, "
        f"roles created: {created}, roles updated: {updated}"
    )
    return 0


def _cmd_generate_secrets(_: argparse.Namespace) -> int:
    import secrets

    print("# Add these lines to backend/.env (keep them secret, never commit them).")
    from app.core.encryption import generate_key

    print(f"OBLIX_TOKEN_PEPPER={secrets.token_urlsafe(48)}")
    print(f"OBLIX_ENCRYPTION_KEYS=v1:{generate_key()}")
    print("OBLIX_ACTIVE_KEY_VERSION=v1")
    return 0


def _cmd_reencrypt(args: argparse.Namespace) -> int:
    from app.services.credential_service import CredentialService

    with get_sessionmaker()() as db:
        count = CredentialService(db).reencrypt_all(dry_run=args.dry_run)
    verb = "would be" if args.dry_run else "were"
    print(f"{count} credential(s) {verb} re-encrypted with the active key.")
    return 0


def _cmd_prune_request_logs(args: argparse.Namespace) -> int:
    from app.services.request_log_service import prune

    with get_sessionmaker()() as db:
        removed = prune(db, older_than_days=args.days)
    print(f"{removed} request log row(s) older than {args.days} day(s) removed.")
    return 0


def _read_password(args: argparse.Namespace) -> str:
    if args.password_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    first = getpass.getpass("Password: ")
    second = getpass.getpass("Repeat password: ")
    if first != second:
        raise SystemExit("Passwords do not match.")
    return first


def _cmd_create_admin(args: argparse.Namespace) -> int:
    password = _read_password(args)
    with get_sessionmaker()() as db:
        sync_rbac(db)
        try:
            admin = create_admin(
                db, email=args.email, full_name=args.name, password=password, roles=args.role
            )
        except OblixError as exc:
            db.rollback()
            print(f"Error: {exc.message}", file=sys.stderr)
            return 1
        db.commit()
        print(f"Administrator created: {admin.email} (roles: {', '.join(args.role)})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="OBLIX management")
    sub = parser.add_subparsers(dest="command", required=True)

    p_sync = sub.add_parser("sync-rbac", help="Create/update built-in roles and permissions")
    p_sync.set_defaults(func=_cmd_sync_rbac)

    p_secrets = sub.add_parser("generate-secrets", help="Print new random secrets for .env")
    p_secrets.set_defaults(func=_cmd_generate_secrets)

    p_reenc = sub.add_parser(
        "reencrypt-credentials", help="Re-encrypt stored credentials with the active key"
    )
    p_reenc.add_argument("--dry-run", action="store_true")
    p_reenc.set_defaults(func=_cmd_reencrypt)

    p_prune = sub.add_parser(
        "prune-request-logs", help="Delete client request logs older than N days"
    )
    p_prune.add_argument("--days", type=int, default=30, choices=range(1, 3651), metavar="DAYS")
    p_prune.set_defaults(func=_cmd_prune_request_logs)

    p_admin = sub.add_parser("create-admin", help="Create an administrator")
    p_admin.add_argument("--email", required=True)
    p_admin.add_argument("--name", required=True)
    p_admin.add_argument(
        "--role",
        action="append",
        choices=sorted(ROLE_DEFINITIONS),
        help="Role to grant (repeatable). Default: super_admin",
    )
    p_admin.add_argument("--password-stdin", action="store_true", help="Read password from stdin")
    p_admin.set_defaults(func=_cmd_create_admin)

    args = parser.parse_args(argv)
    if getattr(args, "command", None) == "create-admin" and not args.role:
        args.role = ["super_admin"]
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
