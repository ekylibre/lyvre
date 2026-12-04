"""éditions comptables, lot E : plaquette des comptes annuels archivée après la clôture définitive

claudedocs/besoins_editions_comptables_exports.md F6.9 : chemin, empreinte SHA-256, date et pages optionnelles
de la plaquette figée, comme `fec_path` / `fec_sha256`.

Revision ID: d5f7a9b1c3e5
Revises: c4e6a8b0d2f3
Create Date: 2026-12-04 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'd5f7a9b1c3e5'
down_revision = 'c4e6a8b0d2f3'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('fiscal_years') as batch:
        batch.add_column(sa.Column('plaquette_path', sa.String(300), nullable=True))
        batch.add_column(sa.Column('plaquette_sha256', sa.String(64), nullable=True))
        batch.add_column(sa.Column('plaquette_archived_at', sa.DateTime(), nullable=True))
        batch.add_column(sa.Column('plaquette_options', sa.String(200), nullable=True))


def downgrade():
    with op.batch_alter_table('fiscal_years') as batch:
        batch.drop_column('plaquette_options')
        batch.drop_column('plaquette_archived_at')
        batch.drop_column('plaquette_sha256')
        batch.drop_column('plaquette_path')
