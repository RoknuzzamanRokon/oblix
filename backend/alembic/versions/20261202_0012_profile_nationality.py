"""profile nationality

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-02 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '0012'
down_revision: str | None = '0011'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Nullable: existing profiles stay NULL (not set).
    with op.batch_alter_table('supplier_api_profiles', schema=None) as batch_op:
        batch_op.add_column(sa.Column('nationality', sa.String(length=2), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('supplier_api_profiles', schema=None) as batch_op:
        batch_op.drop_column('nationality')
