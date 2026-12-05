"""Admin (dashboard) API router: /api/v1/admin/*"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.admin import (
    adapters,
    admins,
    audit,
    auth,
    clients,
    connection_config,
    connection_tests,
    credentials,
    dashboard,
    profiles,
    suppliers,
    tokens,
    traffic,
)

admin_router = APIRouter(prefix="/admin")
admin_router.include_router(auth.router)
admin_router.include_router(admins.router)
admin_router.include_router(audit.router)
admin_router.include_router(clients.router)
admin_router.include_router(suppliers.router)
admin_router.include_router(tokens.router)
admin_router.include_router(profiles.router)
admin_router.include_router(credentials.router)
admin_router.include_router(adapters.router)
admin_router.include_router(connection_config.router)
admin_router.include_router(connection_tests.router)
admin_router.include_router(dashboard.router)
admin_router.include_router(traffic.router)
