"""eLonghotel supplier slug back to elonghotel

On 2026-12-07 OBLIX kept a slug's case for a few hours, and the eLong supplier was created
with the slug `eLonghotel`. Slugs are lower case again and the adapter's slug is
`elonghotel`: without this the row finds no adapter. Slug and code cannot be changed from
the dashboard, so this writes the row's slug in lower case. Its connections, credentials,
capabilities and allowed hosts point at the row's id and stay as they are. Request logs
written as `eLonghotel` get the same spelling, so Live traffic shows one supplier.

Changes nothing when there is no `eLonghotel` row. Downgrade changes nothing: the code of
that day matched slugs ignoring case, so it works with `elonghotel` too.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-08 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD = "eLonghotel"
_NEW = "elonghotel"


def upgrade() -> None:
    bind = op.get_bind()
    params = {"old": _OLD, "new": _NEW}
    bind.execute(sa.text("UPDATE suppliers SET slug = :new WHERE slug = :old"), params)
    bind.execute(
        sa.text("UPDATE client_request_logs SET supplier_slug = :new WHERE supplier_slug = :old"),
        params,
    )


def downgrade() -> None:
    pass
