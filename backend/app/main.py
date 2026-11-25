"""FastAPI application factory."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.encryption import encryption_configured
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.tokens import tokens_configured
from app.middleware.request_context import RequestContextMiddleware
from app.supplier_adapters.registry import load_builtin_adapters


def _check_secrets(settings: Settings) -> None:
    problems: list[str] = []
    if not tokens_configured():
        problems.append("OBLIX_TOKEN_PEPPER is missing or shorter than 32 characters")
    if not encryption_configured():
        problems.append("OBLIX_ENCRYPTION_KEYS is missing or invalid")
    if not problems:
        return
    message = "; ".join(problems) + "."
    if settings.is_production:
        raise RuntimeError(message)
    logging.getLogger("oblix.startup").warning(
        "%s Related features are unavailable until configured.", message
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_json)
    _check_secrets(settings)
    load_builtin_adapters(include_development=not settings.is_production)

    app = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description="OBLIX - The Hidden Core. Centralized supplier connection platform.",
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/api/openapi.json",
    )
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
