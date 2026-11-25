import pytest

from app.core.encryption import (
    DecryptionError,
    EncryptionConfigError,
    Keyring,
    credential_aad,
    decrypt,
    encrypt,
    generate_key,
    get_keyring,
    key_version_of,
)

AAD = credential_aad(1, "password")


@pytest.fixture
def ring():
    return Keyring.parse(f"v1:{generate_key()}")


def test_roundtrip_and_not_plaintext(ring):
    blob = encrypt("s3cr3t-Päss", AAD, ring)
    assert "s3cr3t" not in blob
    assert blob.startswith("v1:v1:")
    assert decrypt(blob, AAD, ring) == "s3cr3t-Päss"


def test_unique_nonce_each_time(ring):
    a, b = encrypt("same", AAD, ring), encrypt("same", AAD, ring)
    assert a != b
    assert a.split(":")[2] != b.split(":")[2]


def test_wrong_key_fails(ring):
    blob = encrypt("value", AAD, ring)
    other = Keyring.parse(f"v1:{generate_key()}")
    with pytest.raises(DecryptionError):
        decrypt(blob, AAD, other)


def test_tampered_ciphertext_fails(ring):
    blob = encrypt("value", AAD, ring)
    prefix, ct = blob.rsplit(":", 1)
    flipped = ct[:-2] + ("A" if ct[-2] != "A" else "B") + ct[-1]
    with pytest.raises(DecryptionError):
        decrypt(f"{prefix}:{flipped}", AAD, ring)


def test_aad_binds_profile_and_key(ring):
    blob = encrypt("value", credential_aad(1, "password"), ring)
    with pytest.raises(DecryptionError):
        decrypt(blob, credential_aad(2, "password"), ring)  # copied to another profile
    with pytest.raises(DecryptionError):
        decrypt(blob, credential_aad(1, "api_key"), ring)  # renamed key


def test_key_rotation(ring):
    old_blob = encrypt("value", AAD, ring)
    rotated = Keyring(
        keys={**ring.keys, "v2": Keyring.parse(f"v2:{generate_key()}").keys["v2"]},
        active_version="v2",
    )
    new_blob = encrypt("value", AAD, rotated)
    assert key_version_of(old_blob) == "v1" and key_version_of(new_blob) == "v2"
    assert decrypt(old_blob, AAD, rotated) == "value"
    only_v2 = Keyring(keys={"v2": rotated.keys["v2"]}, active_version="v2")
    with pytest.raises(DecryptionError, match="not available"):
        decrypt(old_blob, AAD, only_v2)


@pytest.mark.parametrize("blob", ["", "plain", "v0:v1:a:b", "v1:v1:!!!:???", "v1:v1:AAAA:AAAA"])
def test_malformed_blobs(ring, blob):
    with pytest.raises(DecryptionError):
        decrypt(blob, AAD, ring)


@pytest.mark.parametrize(
    "spec",
    [
        "",
        "nokey",
        "v1:short",
        "v1:" + generate_key() + ",v1:" + generate_key(),
        "bad version:" + generate_key(),
    ],
)
def test_bad_key_specs(spec):
    with pytest.raises(EncryptionConfigError):
        Keyring.parse(spec)


def test_active_version_selection():
    k1, k2 = generate_key(), generate_key()
    assert Keyring.parse(f"v1:{k1},v2:{k2}").active_version == "v2"
    assert Keyring.parse(f"v1:{k1},v2:{k2}", "v1").active_version == "v1"
    with pytest.raises(EncryptionConfigError):
        Keyring.parse(f"v1:{k1}", "v9")


def test_repr_hides_keys(ring):
    assert ring.keys["v1"].hex() not in repr(ring)


def test_keyring_from_settings():
    ring = get_keyring()
    assert ring.active_version == "test"
    assert decrypt(encrypt("x", AAD), AAD) == "x"


def test_errors_do_not_contain_plaintext(ring):
    blob = encrypt("TOPSECRET", AAD, ring)
    try:
        decrypt(blob, credential_aad(9, "x"), ring)
    except DecryptionError as exc:
        assert "TOPSECRET" not in str(exc)
