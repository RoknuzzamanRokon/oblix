"""Client-facing API routers.

- /api/v1/client/me, /api/v1/client/connections[/{supplier}]   identity + safe metadata
- /api/v1/connections/{supplier}/{operation}                     supplier operations
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.client import connections, me

client_router = APIRouter()
client_router.include_router(connections.meta_router)
client_router.include_router(me.router, prefix="/client")

# Mounted at /api/v1 (not under /client) to match /api/v1/connections/{supplier}/{op}.
operations_router = connections.operations_router
