"""livraisons clients, lot L2 : commandes clients (sales.kind = order)

claudedocs/design_livraisons.md § 2.1 : date de livraison souhaitée, motif du solde, commande d'origine d'une
facture ; commande d'origine d'un bon de livraison.

Revision ID: a2c4e6f8b0d1
Revises: f1b3d5e7a9c2
Create Date: 2026-12-02 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'a2c4e6f8b0d1'
down_revision = 'f1b3d5e7a9c2'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('sales') as batch:
        batch.add_column(sa.Column('requested_date', sa.Date(), nullable=True))
        batch.add_column(sa.Column('closed_reason', sa.Text(), nullable=True))
        batch.add_column(sa.Column('order_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_sales_order_id', 'sales', ['order_id'], ['id'], ondelete='SET NULL')
    with op.batch_alter_table('delivery_notes') as batch:
        batch.add_column(sa.Column('order_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_delivery_notes_order_id', 'sales', ['order_id'], ['id'], ondelete='SET NULL')
        batch.create_index('ix_delivery_notes_order_id', ['order_id'])


def downgrade():
    with op.batch_alter_table('delivery_notes') as batch:
        batch.drop_index('ix_delivery_notes_order_id')
        batch.drop_constraint('fk_delivery_notes_order_id', type_='foreignkey')
        batch.drop_column('order_id')
    with op.batch_alter_table('sales') as batch:
        batch.drop_constraint('fk_sales_order_id', type_='foreignkey')
        batch.drop_column('order_id')
        batch.drop_column('closed_reason')
        batch.drop_column('requested_date')
