"""stuba supplier renamed to stuba-tgx

The Stuba adapter calls TravelgateX, not Stuba, so its slug is now `stuba-tgx`. The slug
`stuba` is kept for an adapter that calls Stuba directly. Slug and code cannot be changed
from the dashboard (client URLs depend on them), so this renames the supplier row. Its
connections, credentials, capabilities and allowed hosts point at the row's id and stay
as they are. Request logs keep the slug they were written with.

Changes nothing when there is no `stuba` row, or when `stuba-tgx` already exists.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-03 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0013'
down_revision: str | None = '0012'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _rename(old_slug: str, new_slug: str, new_code: str, new_name: str) -> None:
    bind = op.get_bind()
    taken = bind.execute(
        sa.text("SELECT id FROM suppliers WHERE slug = :slug"), {"slug": new_slug}
    ).first()
    if taken is not None:
        return
    bind.execute(
        sa.text(
            "UPDATE suppliers SET slug = :new_slug, supplier_code = :new_code, "
            "supplier_name = :new_name WHERE slug = :old_slug"
        ),
        {"old_slug": old_slug, "new_slug": new_slug, "new_code": new_code, "new_name": new_name},
    )


def upgrade() -> None:
    _rename('stuba', 'stuba-tgx', 'STUBA-TGX', 'Stuba-TGX')


def downgrade() -> None:
    # "Stuba Hotel" is the name the row had before 0013.
    _rename('stuba-tgx', 'stuba', 'STUBA', 'Stuba Hotel')
