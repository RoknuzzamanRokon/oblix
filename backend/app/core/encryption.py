"""AES-256-GCM authenticated encryption for supplier secrets.

Blob format (ASCII, stored in a TEXT column):
    v1:<key_version>:<base64url(nonce 12 bytes)>:<base64url(ciphertext || 16-byte tag)>

- A fresh random 96-bit nonce per encryption (never reused with the same key).
- Associated data (AAD) binds a ciphertext to its owner, e.g. profile + credential key,
  so a value copied to another profile or key fails authentication.
- Keys live outside the database and Git (env or a secret file) and carry a version so
  stored values can be re-encrypted during rotation.
"""

from __future__ import annotations

import base64
import binascii
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

FORMAT_VERSION = "v1"
NONCE_BYTES = 12
KEY_BYTES = 32
_VERSION_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


class EncryptionConfigError(RuntimeError):
    """Keys are missing or malformed. Message never contains key material."""


class DecryptionError(RuntimeError):
    """Ciphertext could not be authenticated/decrypted. Message never contains data."""


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


@dataclass(frozen=True)
class Keyring:
    keys: dict[str, bytes]
    active_version: str

    def __repr__(self) -> str:  # never print key bytes
        return f"Keyring(versions={sorted(self.keys)}, active={self.active_version!r})"

    @classmethod
    def parse(cls, spec: str, active_version: str | None = None) -> Keyring:
        keys: dict[str, bytes] = {}
        order: list[str] = []
        for raw in spec.replace("\n", ",").split(","):
            item = raw.strip()
            if not item or item.startswith("#"):
                continue
            version, sep, encoded = item.partition(":")
            version = version.strip()
            if not sep or not _VERSION_RE.match(version):
                raise EncryptionConfigError("Each key must look like 'version:base64key'.")
            try:
                key = _b64d(encoded.strip())
            except (binascii.Error, ValueError) as exc:
                raise EncryptionConfigError(f"Key {version!r} is not valid base64.") from exc
            if len(key) != KEY_BYTES:
                raise EncryptionConfigError(f"Key {version!r} must be exactly 32 bytes.")
            if version in keys:
                raise EncryptionConfigError(f"Key version {version!r} is listed twice.")
            keys[version] = key
            order.append(version)
        if not keys:
            raise EncryptionConfigError("No encryption keys configured.")
        active = active_version or order[-1]
        if active not in keys:
            raise EncryptionConfigError(f"Active key version {active!r} is not configured.")
        return cls(keys=keys, active_version=active)


def generate_key() -> str:
    return _b64e(os.urandom(KEY_BYTES))


@lru_cache(maxsize=4)
def _cached_keyring(spec: str, active: str | None) -> Keyring:
    return Keyring.parse(spec, active)


def get_keyring() -> Keyring:
    settings = get_settings()
    spec: str | None = None
    if settings.encryption_keys is not None:
        spec = settings.encryption_keys.get_secret_value()
    elif settings.encryption_keys_file:
        try:
            spec = Path(settings.encryption_keys_file).read_text(encoding="utf-8")
        except OSError as exc:
            raise EncryptionConfigError("Encryption keys file cannot be read.") from exc
    if not spec or not spec.strip():
        raise EncryptionConfigError("No encryption keys configured.")
    return _cached_keyring(spec, settings.active_key_version)


def encryption_configured() -> bool:
    try:
        get_keyring()
    except EncryptionConfigError:
        return False
    return True


def encrypt(plaintext: str, aad: bytes, keyring: Keyring | None = None) -> str:
    ring = keyring or get_keyring()
    version = ring.active_version
    nonce = os.urandom(NONCE_BYTES)
    ciphertext = AESGCM(ring.keys[version]).encrypt(nonce, plaintext.encode("utf-8"), aad)
    return f"{FORMAT_VERSION}:{version}:{_b64e(nonce)}:{_b64e(ciphertext)}"


def key_version_of(blob: str) -> str:
    parts = blob.split(":")
    if len(parts) != 4 or parts[0] != FORMAT_VERSION:
        raise DecryptionError("Unsupported ciphertext format.")
    return parts[1]


def decrypt(blob: str, aad: bytes, keyring: Keyring | None = None) -> str:
    ring = keyring or get_keyring()
    parts = blob.split(":")
    if len(parts) != 4 or parts[0] != FORMAT_VERSION:
        raise DecryptionError("Unsupported ciphertext format.")
    _, version, nonce_b64, ct_b64 = parts
    key = ring.keys.get(version)
    if key is None:
        raise DecryptionError(f"Encryption key version {version!r} is not available.")
    try:
        nonce = _b64d(nonce_b64)
        ciphertext = _b64d(ct_b64)
    except (binascii.Error, ValueError) as exc:
        raise DecryptionError("Malformed ciphertext.") from exc
    if len(nonce) != NONCE_BYTES:
        raise DecryptionError("Malformed ciphertext.")
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, aad).decode("utf-8")
    except InvalidTag as exc:
        raise DecryptionError("Ciphertext authentication failed.") from exc


def credential_aad(profile_id: int, credential_key: str) -> bytes:
    """AAD binding a supplier credential to its profile and key name."""
    return f"oblix:credential:profile:{profile_id}|key:{credential_key}".encode()
