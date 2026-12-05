"""Relevés de compte : retrait tracé (issue #3, RB2) ; un seul relevé en vigueur par compte et par mois

Revision ID: c4d6e8f0a2b4
Revises: e8f0a2c4b6d9
Create Date: 2026-12-05
"""
import sqlalchemy as sa
from alembic import op

revision = 'c4d6e8f0a2b4'
down_revision = 'e8f0a2c4b6d9'
branch_labels = None
depends_on = None

ACTIVE = sa.text("removed_at IS NULL")


def upgrade():
    with op.batch_alter_table('bank_statements', schema=None) as batch_op:
        batch_op.add_column(sa.Column('removed_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('removed_by_user_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('removed_reason', sa.String(length=300), nullable=True))
        batch_op.drop_constraint('uq_bank_statements_period', type_='unique')
    op.create_index('uq_bank_statements_active', 'bank_statements', ['bank_account_id', 'period'], unique=True,
                    sqlite_where=ACTIVE, postgresql_where=ACTIVE)


def downgrade():
    op.drop_index('uq_bank_statements_active', table_name='bank_statements')
    with op.batch_alter_table('bank_statements', schema=None) as batch_op:
        batch_op.create_unique_constraint('uq_bank_statements_period', ['bank_account_id', 'period'])
        batch_op.drop_column('removed_reason')
        batch_op.drop_column('removed_by_user_id')
        batch_op.drop_column('removed_at')
