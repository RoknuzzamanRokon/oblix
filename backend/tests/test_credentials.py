import json
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.encryption import Keyring, generate_key
from app.core.errors import OblixError
from app.db.base import utcnow
from app.db.models.audit import AuditLog
from app.db.models.credential import SupplierCredential
from app.services.credential_service import CredentialService

from .helpers import login, make_admin, make_client, make_profile, make_supplier, set_credentials

SECRET = "Sup3r-Secret-Supplier-Pw!"


def _setup(client, db, roles=None):
    make_admin(db, roles=roles)
    h = {"X-CSRF-Token": login(client)}
    profile = make_profile(db, make_client(db), make_supplier(db))
    return h, profile, f"/api/v1/admin/profiles/{profile.id}/credentials"


def test_put_encrypts_and_get_is_masked(client, db, capsys):
    h, _profile, url = _setup(client, db)
    res = client.put(
        url,
        json={
            "credentials": [
                {
                    "credential_key": "UserName",
                    "value": "agency-user",
                    "credential_type": "username",
                },
                {"credential_key": "password", "value": SECRET, "credential_type": "password"},
            ]
        },
        headers=h,
    )
    assert res.status_code == 200, res.text
    assert res.headers["cache-control"] == "no-store"
    assert SECRET not in res.text and "agency-user" not in res.text
    listed = client.get(url).json()["credentials"]
    assert [c["credential_key"] for c in listed] == ["password", "username"]
    assert all(c["is_set"] and c["masked_value"] == "••••••••" for c in listed)

    rows = db.scalars(select(SupplierCredential)).all()
    assert all(
        SECRET not in r.encrypted_value and r.encrypted_value.startswith("v1:test:") for r in rows
    )

    audit = db.scalars(select(AuditLog).where(AuditLog.action == "credential.updated")).one()
    assert audit.safe_metadata == {"keys": ["password", "username"]}
    dump = json.dumps([a.safe_metadata for a in db.scalars(select(AuditLog))])
    assert SECRET not in dump

    out = capsys.readouterr().out
    assert SECRET not in out and "agency-user" not in out


def test_replace_tracks_rotation_and_remove(client, db):
    h, profile, url = _setup(client, db)
    client.put(
        url, json={"credentials": [{"credential_key": "api_key", "value": "one"}]}, headers=h
    )
    first = db.scalars(select(SupplierCredential)).one().encrypted_value
    client.put(
        url, json={"credentials": [{"credential_key": "api_key", "value": "two"}]}, headers=h
    )
    row = db.scalars(select(SupplierCredential)).one()
    db.refresh(row)
    assert row.encrypted_value != first
    assert row.last_rotated_at is not None
    assert CredentialService(db).load_secrets(profile, ["api_key"])["api_key"] == "two"

    res = client.put(url, json={"remove": ["api_key"]}, headers=h)
    assert res.json()["credentials"] == []
    actions = [a.action for a in db.scalars(select(AuditLog).order_by(AuditLog.id))]
    assert actions[-1] == "credential.deleted"


@pytest.mark.parametrize(
    "body",
    [
        {
            "credentials": [
                {"credential_key": "a", "value": "x"},
                {"credential_key": "A", "value": "y"},
            ]
        },
        {"credentials": [{"credential_key": "a", "value": "x"}], "remove": ["a"]},
        {"credentials": [{"credential_key": "a", "value": ""}]},
        {"credentials": [{"credential_key": "bad key", "value": "x"}]},
        {"credentials": [{"credential_key": "a", "value": "x", "credential_type": "nope"}]},
    ],
)
def test_invalid_updates(client, db, body):
    h, _, url = _setup(client, db)
    assert client.put(url, json=body, headers=h).status_code == 422


def test_validation_error_never_echoes_secret(client, db):
    h, _, url = _setup(client, db)
    res = client.put(
        url, json={"credentials": [{"credential_key": "bad key", "value": SECRET}]}, headers=h
    )
    assert SECRET not in res.text


def test_load_secrets_only_required_keys(db):
    profile = make_profile(db, make_client(db), make_supplier(db))
    set_credentials(db, profile, {"username": "u", "password": "p", "unused": "z"})
    bag = CredentialService(db).load_secrets(profile, ["username", "password"])
    assert dict(bag) == {"username": "u", "password": "p"}
    assert "p" not in repr(bag).replace("password", "")
    assert repr(bag) == "SecretBag(keys=['password', 'username'])"


def test_load_secrets_missing_and_expired(db):
    profile = make_profile(db, make_client(db), make_supplier(db))
    set_credentials(db, profile, {"username": "u"})
    with pytest.raises(OblixError) as missing:
        CredentialService(db).load_secrets(profile, ["username", "password"])
    assert missing.value.code == "CREDENTIAL_CONFIGURATION_ERROR"
    assert "password" in missing.value.message

    row = db.scalars(select(SupplierCredential)).one()
    row.expires_at = utcnow() - timedelta(days=1)
    db.commit()
    with pytest.raises(OblixError, match="expired"):
        CredentialService(db).load_secrets(profile, ["username"])


def test_ciphertext_copied_between_profiles_fails(db):
    x, y, tbo = make_client(db, "XCLIENT"), make_client(db, "YCLIENT"), make_supplier(db)
    px, py = make_profile(db, x, tbo, "XP"), make_profile(db, y, tbo, "YP")
    set_credentials(db, px, {"password": "x-secret"})
    stolen = db.scalars(select(SupplierCredential)).one()
    db.add(
        SupplierCredential(
            profile_id=py.id,
            credential_key="password",
            encrypted_value=stolen.encrypted_value,
            encryption_key_version=stolen.encryption_key_version,
            credential_type="password",
        )
    )
    db.commit()
    with pytest.raises(OblixError) as exc:
        CredentialService(db).load_secrets(py, ["password"])
    assert exc.value.code == "CREDENTIAL_CONFIGURATION_ERROR"
    assert "x-secret" not in exc.value.message


def test_reencrypt_moves_rows_to_active_key(db, monkeypatch):
    from app.core import encryption

    profile = make_profile(db, make_client(db), make_supplier(db))
    set_credentials(db, profile, {"password": "p1", "username": "u1"})
    old = encryption.get_keyring()
    rotated = Keyring(
        keys={**old.keys, "v2": Keyring.parse(f"v2:{generate_key()}").keys["v2"]},
        active_version="v2",
    )
    monkeypatch.setattr("app.services.credential_service.get_keyring", lambda: rotated)

    svc = CredentialService(db)
    assert svc.reencrypt_all(dry_run=True) == 2
    assert svc.reencrypt_all() == 2
    assert {r.encryption_key_version for r in db.scalars(select(SupplierCredential))} == {"v2"}
    assert svc.reencrypt_all() == 0
    assert dict(svc.load_secrets(profile, ["password", "username"])) == {
        "password": "p1",
        "username": "u1",
    }


def test_permissions(client, db):
    h, _, url = _setup(client, db, roles=["read_only"])
    assert client.get(url).status_code == 200
    assert client.put(url, json={"credentials": []}, headers=h).status_code == 403


def test_unknown_profile(client, db):
    _h, _, _ = _setup(client, db)
    assert client.get("/api/v1/admin/profiles/999/credentials").status_code == 404
