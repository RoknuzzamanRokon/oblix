"""Version 1 API router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import health
from app.api.v1.admin.router import admin_router
from app.api.v1.client.router import client_router, operations_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(admin_router)
api_router.include_router(client_router)
api_router.include_router(operations_router)
