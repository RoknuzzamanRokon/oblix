"""client request logs

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-28 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

import app.db.base


revision: str = '0011'
down_revision: str | None = '0010'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), 'sqlite')


def upgrade() -> None:
    op.create_table('client_request_logs',
    sa.Column('id', ID, autoincrement=True, nullable=False),
    sa.Column('client_id', ID, nullable=False),
    sa.Column('token_id', ID, nullable=True),
    sa.Column('profile_id', ID, nullable=True),
    sa.Column('environment', sa.String(length=20), nullable=False),
    sa.Column('method', sa.String(length=10), nullable=False),
    sa.Column('endpoint', sa.String(length=200), nullable=False),
    sa.Column('supplier_slug', sa.String(length=100), nullable=True),
    sa.Column('operation', sa.String(length=40), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('http_status', sa.Integer(), nullable=False),
    sa.Column('error_code', sa.String(length=60), nullable=True),
    sa.Column('supplier_status', sa.Integer(), nullable=True),
    sa.Column('latency_ms', sa.Integer(), nullable=False),
    sa.Column('attempts', sa.Integer(), nullable=False),
    sa.Column('request_id', sa.String(length=64), nullable=True),
    sa.Column('created_at', app.db.base.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['client_id'], ['clients.id'], name=op.f('fk_client_request_logs_client_id_clients'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['token_id'], ['client_api_tokens.id'], name=op.f('fk_client_request_logs_token_id_client_api_tokens'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['profile_id'], ['supplier_api_profiles.id'], name=op.f('fk_client_request_logs_profile_id_supplier_api_profiles'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_client_request_logs'))
    )
    with op.batch_alter_table('client_request_logs', schema=None) as batch_op:
        batch_op.create_index('ix_client_request_logs_client_id_id', ['client_id', 'id'], unique=False)
        batch_op.create_index('ix_client_request_logs_created_at', ['created_at'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('client_request_logs', schema=None) as batch_op:
        batch_op.drop_index('ix_client_request_logs_created_at')
        batch_op.drop_index('ix_client_request_logs_client_id_id')

    op.drop_table('client_request_logs')
