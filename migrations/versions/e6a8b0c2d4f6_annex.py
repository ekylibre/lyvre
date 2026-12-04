"""éditions comptables, lot F : annexe des comptes annuels pré-rédigée par l'assistant

claudedocs/besoins_editions_comptables_exports.md F6.10 : sections de l'annexe par exercice, validation portée
par l'exercice, conversations de l'assistant réservées à la pré-rédaction (`purpose`, hors de la liste).

Revision ID: e6a8b0c2d4f6
Revises: d5f7a9b1c3e5
Create Date: 2026-12-04 20:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'e6a8b0c2d4f6'
down_revision = 'd5f7a9b1c3e5'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'annex_sections',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('fiscal_year_id', sa.Integer(), sa.ForeignKey('fiscal_years.id', ondelete='CASCADE'),
                  nullable=False),
        sa.Column('key', sa.String(30), nullable=False),
        sa.Column('body_html', sa.Text(), nullable=False, server_default=''),
        sa.Column('drafted_at', sa.DateTime(), nullable=True),
        sa.Column('edited', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.Column('updated_by_user_id', sa.Integer(), nullable=True),
        sa.UniqueConstraint('fiscal_year_id', 'key', name='uq_annex_sections_fy_key'),
    )
    op.create_index('ix_annex_sections_fiscal_year_id', 'annex_sections', ['fiscal_year_id'])
    with op.batch_alter_table('fiscal_years') as batch:
        batch.add_column(sa.Column('annex_validated_at', sa.DateTime(), nullable=True))
        batch.add_column(sa.Column('annex_validated_by_user_id', sa.Integer(), nullable=True))
    with op.batch_alter_table('assistant_conversations') as batch:
        batch.add_column(sa.Column('purpose', sa.String(20), nullable=True))


def downgrade():
    with op.batch_alter_table('assistant_conversations') as batch:
        batch.drop_column('purpose')
    with op.batch_alter_table('fiscal_years') as batch:
        batch.drop_column('annex_validated_by_user_id')
        batch.drop_column('annex_validated_at')
    op.drop_index('ix_annex_sections_fiscal_year_id', 'annex_sections')
    op.drop_table('annex_sections')
