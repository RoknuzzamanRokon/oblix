"""Application settings loaded from environment variables / .env file."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field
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

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
