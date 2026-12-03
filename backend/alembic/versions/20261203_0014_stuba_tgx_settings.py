"""stuba-tgx connections keep their TravelgateX access and client

TravelgateX's access and client are now required settings of each stuba-tgx connection:
the adapter no longer falls back to 32093 / globaltravel. Connections made before that
used those defaults, so this writes them into each connection that does not set them.
Its calls go on exactly as before. A connection that already sets a value keeps it.

Downgrade keeps the values: the code before this read the same values as its defaults.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-03 12:00:00
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

import app.db.base

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The values the adapter used when a connection did not set them.
_FORMER_DEFAULTS = {"access": "32093", "client": "globaltravel"}

_suppliers = sa.table("suppliers", sa.column("id", sa.Integer), sa.column("slug", sa.String))
_profiles = sa.table(
    "supplier_api_profiles", sa.column("id", sa.Integer), sa.column("supplier_id", sa.Integer)
)
_auth = sa.table(
    "supplier_auth_configs",
    sa.column("id", sa.Integer),
    sa.column("profile_id", sa.Integer),
    sa.column("auth_type", sa.String),
    sa.column("auth_config", sa.JSON),
    sa.column("token_endpoint", sa.String),
    sa.column("created_at", app.db.base.UTCDateTime()),
    sa.column("updated_at", app.db.base.UTCDateTime()),
)


def upgrade() -> None:
    bind = op.get_bind()
    supplier_id = bind.execute(
        sa.select(_suppliers.c.id).where(_suppliers.c.slug == "stuba-tgx")
    ).scalar()
    if supplier_id is None:
        return
    profile_ids = (
        bind.execute(sa.select(_profiles.c.id).where(_profiles.c.supplier_id == supplier_id))
        .scalars()
        .all()
    )
    now = datetime.now(UTC)
    for profile_id in profile_ids:
        row = bind.execute(
            sa.select(_auth.c.id, _auth.c.auth_config).where(_auth.c.profile_id == profile_id)
        ).first()
        if row is None:
            bind.execute(
                _auth.insert().values(
                    profile_id=profile_id,
                    auth_type="custom",
                    auth_config=dict(_FORMER_DEFAULTS),
                    token_endpoint=None,
                    created_at=now,
                    updated_at=now,
                )
            )
            continue
        config = dict(row.auth_config or {})
        added = {k: v for k, v in _FORMER_DEFAULTS.items() if not str(config.get(k) or "").strip()}
        if added:
            bind.execute(
                _auth.update()
                .where(_auth.c.id == row.id)
                .values(auth_config={**config, **added}, updated_at=now)
            )


def downgrade() -> None:
    pass
