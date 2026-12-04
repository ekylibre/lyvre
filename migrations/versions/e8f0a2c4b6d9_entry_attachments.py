"""pièces justificatives jointes aux écritures (issue #3)

claudedocs/besoins_microba_partie_double_pieces.md § PJ.

Revision ID: e8f0a2c4b6d9
Revises: f7b9c1d3e5a7
Create Date: 2026-12-04 23:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'e8f0a2c4b6d9'
down_revision = 'f7b9c1d3e5a7'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'entry_attachments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('entry_id', sa.Integer(), sa.ForeignKey('journal_entries.id', ondelete='SET NULL'), nullable=True),
        sa.Column('entry_reference', sa.String(50), nullable=True),
        sa.Column('path', sa.String(300), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('mime', sa.String(60), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('sha256', sa.String(64), nullable=False),
        sa.Column('source', sa.String(20), nullable=False, server_default='upload'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('created_by_user_id', sa.Integer(), nullable=True),
        sa.Column('removed_at', sa.DateTime(), nullable=True),
        sa.Column('removed_by_user_id', sa.Integer(), nullable=True),
        sa.Column('removed_reason', sa.String(300), nullable=True),
    )
    op.create_index('ix_entry_attachments_entry_id', 'entry_attachments', ['entry_id'])


def downgrade():
    op.drop_index('ix_entry_attachments_entry_id', table_name='entry_attachments')
    op.drop_table('entry_attachments')
