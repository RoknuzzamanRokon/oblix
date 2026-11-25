"""Admin (dashboard) API router: /api/v1/admin/*"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.admin import admins, audit, auth, clients, suppliers

admin_router = APIRouter(prefix="/admin")
admin_router.include_router(auth.router)
admin_router.include_router(admins.router)
admin_router.include_router(audit.router)
admin_router.include_router(clients.router)
admin_router.include_router(suppliers.router)
