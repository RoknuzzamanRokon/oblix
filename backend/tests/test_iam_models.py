import subprocess
import sys

import pytest
from sqlalchemy import select

from app.core.errors import OblixError
from app.core.permissions import Perm
from app.core.security import verify_password
from app.db.models.iam import AdminUser, Role
from app.services.admin_service import create_admin
from app.services.rbac_service import sync_rbac

from .conftest import BACKEND_DIR

STRONG = "Str0ng-Passw0rd!"


def test_sync_rbac_creates_catalogue_and_is_idempotent(db):
    first = sync_rbac(db)
    db.commit()
    assert len(first.permissions_created) == len(Perm)
    assert set(first.roles_created) == {"super_admin", "admin", "operator", "read_only"}
    second = sync_rbac(db)
    db.commit()
    assert second.permissions_created == []
    assert second.roles_created == []
    assert second.roles_updated == []


def test_role_grants(db):
    sync_rbac(db)
    roles = {r.name: {p.code for p in r.permissions} for r in db.scalars(select(Role))}
    assert roles["super_admin"] == {p.value for p in Perm}
    assert Perm.ADMINS_WRITE not in roles["admin"]
    assert Perm.CREDENTIALS_REVEAL not in roles["admin"]
    assert Perm.CREDENTIALS_WRITE in roles["operator"]
    assert Perm.TOKENS_WRITE not in roles["operator"]
    assert all(code.endswith(".read") for code in roles["read_only"])


def test_create_admin_hashes_password(db):
    sync_rbac(db)
    admin = create_admin(
        db, email=" Admin@Example.com ", full_name="Root", password=STRONG, roles=["super_admin"]
    )
    db.commit()
    stored = db.scalar(select(AdminUser).where(AdminUser.id == admin.id))
    assert stored.email == "admin@example.com"
    assert STRONG not in stored.password_hash
    assert stored.password_hash.startswith("$argon2id$")
    assert verify_password(stored.password_hash, STRONG)
    assert not verify_password(stored.password_hash, "wrong-password")
    assert Perm.ADMINS_WRITE.value in stored.permission_codes()


def test_create_admin_rejects_duplicates_and_weak_passwords(db):
    sync_rbac(db)
    create_admin(db, email="a@example.com", full_name="A", password=STRONG, roles=["admin"])
    with pytest.raises(OblixError) as dup:
        create_admin(db, email="A@example.com", full_name="A", password=STRONG, roles=["admin"])
    assert dup.value.code == "CONFLICT"
    with pytest.raises(OblixError) as weak:
        create_admin(db, email="b@example.com", full_name="B", password="short", roles=["admin"])
    assert weak.value.code == "VALIDATION_ERROR"
    with pytest.raises(OblixError):
        create_admin(db, email="c@example.com", full_name="C", password=STRONG, roles=["nope"])


def test_verify_password_unknown_user_returns_false():
    assert verify_password(None, "anything") is False


def test_cli_create_admin(tmp_path, migrated_template):
    import shutil

    db_file = tmp_path / "cli.db"
    shutil.copy(migrated_template, db_file)
    env = {"OBLIX_DATABASE_URL": f"sqlite:///{db_file}", "PATH": "", "OBLIX_ENVIRONMENT": "test"}
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "app.cli",
            "create-admin",
            "--email",
            "root@example.com",
            "--name",
            "Root",
            "--password-stdin",
        ],
        input=STRONG + "\n",
        capture_output=True,
        text=True,
        cwd=BACKEND_DIR,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "root@example.com" in proc.stdout
    assert STRONG not in proc.stdout + proc.stderr
