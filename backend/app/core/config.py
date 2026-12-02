"""Application settings loaded from environment variables / .env file."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

DEFAULT_SQLITE_URL = "sqlite:///./data/oblix.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="OBLIX_",
        extra="ignore",
    )

    app_name: str = "OBLIX"
    app_version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False

    log_level: str = "INFO"
    log_json: bool = True

    # --- Database ------------------------------------------------------------------
    # Either a full SQLAlchemy URL (DATABASE_URL) or the DB_* parts below (MySQL).
    # An explicit DATABASE_URL wins; with neither, a local SQLite file is used.
    database_url: str = Field(
        default="",
        validation_alias=AliasChoices("OBLIX_DATABASE_URL", "DATABASE_URL"),
    )
    db_host: str | None = Field(
        default=None, validation_alias=AliasChoices("OBLIX_DB_HOST", "DB_HOST")
    )
    db_port: int = Field(default=3306, validation_alias=AliasChoices("OBLIX_DB_PORT", "DB_PORT"))
    db_user: str | None = Field(
        default=None, validation_alias=AliasChoices("OBLIX_DB_USER", "DB_USER")
    )
    db_password: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("OBLIX_DB_PASSWORD", "DB_PASSWORD")
    )
    db_name: str = Field(default="oblix", validation_alias=AliasChoices("OBLIX_DB_NAME", "DB_NAME"))
    # CA certificate of the MySQL server (PEM file). When set, the server certificate and
    # host name are verified; without it the connection is still TLS-encrypted, unverified.
    db_ssl_ca: str | None = Field(
        default=None, validation_alias=AliasChoices("OBLIX_DB_SSL_CA", "DB_SSL_CA")
    )

    # --- Admin sessions ----------------------------------------------------------
    session_cookie_name: str = "oblix_session"
    csrf_cookie_name: str = "oblix_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    session_ttl_hours: int = 12
    session_idle_minutes: int = 60
    cookie_secure: bool | None = None  # None -> secure only in production

    # --- Login protection --------------------------------------------------------
    login_max_failures: int = 5
    login_lockout_minutes: int = 15
    login_ip_max_attempts: int = 20
    login_ip_window_seconds: int = 300

    # --- Client API tokens -------------------------------------------------------
    # HMAC key for hashing client tokens. Generate with: python -m app.cli generate-secrets
    token_pepper: SecretStr | None = None
    token_default_expiry_days: int = 365

    # --- Credential encryption (AES-256-GCM) ---------------------------------------
    # Comma-separated "version:base64url-32-byte-key" pairs, e.g. "v1:AbC...,v2:XyZ...".
    # Or point OBLIX_ENCRYPTION_KEYS_FILE at a file (outside Git) with the same content.
    encryption_keys: SecretStr | None = None
    encryption_keys_file: str | None = None
    active_key_version: str | None = None  # default: last key listed

    # --- Outbound supplier calls -------------------------------------------------
    # Resolve supplier host names and refuse private / link-local / reserved addresses.
    ssrf_dns_check: bool = True
    # Largest supplier answer accepted (after decompression). One Travelrobot search of
    # 100 hotels is about 10 MB. Override with OBLIX_SUPPLIER_MAX_RESPONSE_BYTES.
    supplier_max_response_bytes: int = 30 * 1024 * 1024

    # Proxies whose X-Forwarded-For header is trusted (Next.js dev server runs locally).
    trusted_proxies: list[str] = Field(default_factory=lambda: ["127.0.0.1", "::1"])

    @model_validator(mode="after")
    def _resolve_database_url(self) -> Settings:
        if self.database_url:
            return self
        if self.db_host:
            self.database_url = _mysql_url(self)
        else:
            self.database_url = DEFAULT_SQLITE_URL
        return self

    @property
    def secure_cookies(self) -> bool:
        return self.is_production if self.cookie_secure is None else self.cookie_secure

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


def _mysql_url(settings: Settings) -> str:
    """Build a PyMySQL URL from the DB_* parts (password is URL-escaped). Always TLS."""
    query: dict[str, str] = {"charset": "utf8mb4"}
    if settings.db_ssl_ca:
        query["ssl_ca"] = settings.db_ssl_ca  # verify chain + host name
    else:
        query["ssl_check_hostname"] = "false"  # encrypted, server not verified
    url = URL.create(
        "mysql+pymysql",
        username=settings.db_user,
        password=settings.db_password.get_secret_value() if settings.db_password else None,
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
        query=query,
    )
    return url.render_as_string(hide_password=False)


@lru_cache
def get_settings() -> Settings:
    # OBLIX_ENV_FILE overrides the .env path; an empty value disables it (used by tests).
    env_file = os.environ.get("OBLIX_ENV_FILE", ".env") or None
    return Settings(_env_file=env_file)
