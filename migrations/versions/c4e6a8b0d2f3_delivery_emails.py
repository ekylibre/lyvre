"""livraisons clients, lot L4 : envoi des bons de livraison par email (journal `sale_emails`)

claudedocs/design_livraisons.md § 5 : `sale_emails.delivery_note_id`, `sale_emails.sale_id` facultatif.

Revision ID: c4e6a8b0d2f3
Revises: b3d5f7a9c1e2
Create Date: 2026-12-03 09:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'c4e6a8b0d2f3'
down_revision = 'b3d5f7a9c1e2'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('sale_emails') as batch:
        batch.alter_column('sale_id', existing_type=sa.Integer(), nullable=True)
        batch.add_column(sa.Column('delivery_note_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_sale_emails_delivery_note_id', 'delivery_notes', ['delivery_note_id'], ['id'],
                                 ondelete='CASCADE')
        batch.create_index('ix_sale_emails_delivery_note_id', ['delivery_note_id'])


def downgrade():
    op.execute("DELETE FROM sale_emails WHERE sale_id IS NULL")
    with op.batch_alter_table('sale_emails') as batch:
        batch.drop_index('ix_sale_emails_delivery_note_id')
        batch.drop_constraint('fk_sale_emails_delivery_note_id', type_='foreignkey')
        batch.drop_column('delivery_note_id')
        batch.alter_column('sale_id', existing_type=sa.Integer(), nullable=False)
