"""Application settings loaded from environment variables / .env file."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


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

    database_url: str = Field(
        default="sqlite:///./data/oblix.db",
        validation_alias=AliasChoices("OBLIX_DATABASE_URL", "DATABASE_URL"),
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
    supplier_max_response_bytes: int = 10 * 1024 * 1024

    # Proxies whose X-Forwarded-For header is trusted (Next.js dev server runs locally).
    trusted_proxies: list[str] = Field(default_factory=lambda: ["127.0.0.1", "::1"])

    @property
    def secure_cookies(self) -> bool:
        return self.is_production if self.cookie_secure is None else self.cookie_secure

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    # OBLIX_ENV_FILE overrides the .env path; an empty value disables it (used by tests).
    env_file = os.environ.get("OBLIX_ENV_FILE", ".env") or None
    return Settings(_env_file=env_file)
