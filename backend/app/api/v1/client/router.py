"""Client-facing API routers.

- /api/v1/client/*       identity and connection metadata
- /api/v1/connections/*  supplier operations (added with the resolver)
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.client import me

client_router = APIRouter(prefix="/client")
client_router.include_router(me.router)
