"""Health endpoints: liveness (no dependencies) and readiness (database)."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(tags=["health"])
logger = logging.getLogger("oblix.health")


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    environment: str


class ReadinessResponse(BaseModel):
    status: str
    database: str


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get("/health/ready", response_model=ReadinessResponse)
def readiness(db: Annotated[Session, Depends(get_db)]) -> ReadinessResponse | JSONResponse:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Database readiness check failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=503,
            content=ReadinessResponse(status="unavailable", database="error").model_dump(),
        )
    return ReadinessResponse(status="ok", database="ok")
