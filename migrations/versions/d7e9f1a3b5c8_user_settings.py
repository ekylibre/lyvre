"""Réglages par utilisateur dans la base de la structure : tableau de bord, favoris du menu, calculettes (lot TB1)

Revision ID: d7e9f1a3b5c8
Revises: c4d6e8f0a2b4
Create Date: 2026-12-12
"""
import sqlalchemy as sa
from alembic import op

revision = 'd7e9f1a3b5c8'
down_revision = 'c4d6e8f0a2b4'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'user_settings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('user_email', sa.String(length=255), nullable=False),
        sa.Column('dashboard', sa.Text(), nullable=True),
        sa.Column('nav_favorites', sa.Text(), server_default='[]', nullable=False),
        sa.Column('calculator_inputs', sa.Text(), server_default='{}', nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )


def downgrade():
    op.drop_table('user_settings')
