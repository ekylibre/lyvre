"""registre des emprunts (F7a) : fiches et tableaux d'amortissement

claudedocs/design_emprunts.md § 1.

Revision ID: f7b9c1d3e5a7
Revises: e6a8b0c2d4f6
Create Date: 2026-12-04 21:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'f7b9c1d3e5a7'
down_revision = 'e6a8b0c2d4f6'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'loans',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('label', sa.String(200), nullable=False),
        sa.Column('lender', sa.String(200), nullable=True),
        sa.Column('number', sa.String(60), nullable=True),
        sa.Column('principal_cents', sa.Integer(), nullable=False),
        sa.Column('rate_percent', sa.Numeric(7, 4), nullable=False, server_default='0'),
        sa.Column('period', sa.String(10), nullable=False, server_default='month'),
        sa.Column('duration_periods', sa.Integer(), nullable=False),
        sa.Column('start_date', sa.Date(), nullable=False),
        sa.Column('first_due_date', sa.Date(), nullable=True),
        sa.Column('deferral_periods', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('deferral_kind', sa.String(10), nullable=False, server_default='partial'),
        sa.Column('method', sa.String(10), nullable=False, server_default='annuity'),
        sa.Column('insurance_rate_percent', sa.Numeric(7, 4), nullable=True),
        sa.Column('insurance_cents', sa.Integer(), nullable=True),
        sa.Column('account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('interest_account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='SET NULL'), nullable=True),
        sa.Column('insurance_account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='SET NULL'), nullable=True),
        sa.Column('schedule_source', sa.String(10), nullable=False, server_default='computed'),
        sa.Column('source_ref', sa.String(60), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
    )
    op.create_table(
        'loan_installments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('loan_id', sa.Integer(), sa.ForeignKey('loans.id', ondelete='CASCADE'), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('due_date', sa.Date(), nullable=False),
        sa.Column('principal_cents', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('interest_cents', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('insurance_cents', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('remaining_cents', sa.Integer(), nullable=False, server_default='0'),
    )
    op.create_index('ix_loan_installments_loan_id', 'loan_installments', ['loan_id'])


def downgrade():
    op.drop_index('ix_loan_installments_loan_id', 'loan_installments')
    op.drop_table('loan_installments')
    op.drop_table('loans')
