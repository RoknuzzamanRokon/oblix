"""GET /api/v1/client/me — verify a token and identify the calling client."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentClient
from app.schemas.client_api import ClientMe, ClientTokenInfo

router = APIRouter(tags=["client"])


@router.get("/me", response_model=ClientMe)
def me(ctx: CurrentClient) -> ClientMe:
    return ClientMe(
        client_code=ctx.client.client_code,
        client_name=ctx.client.client_name,
        environment=ctx.environment,
        token=ClientTokenInfo(
            name=ctx.token.token_name,
            display_prefix=ctx.token.display_prefix,
            environment=ctx.token.environment,
            scopes=sorted(ctx.scopes),
            expires_at=ctx.token.expires_at,
        ),
    )
