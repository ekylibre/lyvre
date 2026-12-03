"""livraisons clients, lot L3 : commandes permanentes (récurrences de commandes, fréquences hebdomadaires)

claudedocs/design_livraisons.md § 2.3 : `recurrences.target_kind` (invoice | order) et `recurrences.weekday`.

Revision ID: b3d5f7a9c1e2
Revises: a2c4e6f8b0d1
Create Date: 2026-12-02 21:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'b3d5f7a9c1e2'
down_revision = 'a2c4e6f8b0d1'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('recurrences') as batch:
        batch.add_column(sa.Column('target_kind', sa.String(length=8), nullable=False, server_default='invoice'))
        batch.add_column(sa.Column('weekday', sa.Integer(), nullable=True))


def downgrade():
    with op.batch_alter_table('recurrences') as batch:
        batch.drop_column('weekday')
        batch.drop_column('target_kind')
