"""livraisons clients, lot L1 : bons de livraison, adresse de livraison du client et de la facture

claudedocs/design_livraisons.md § 2 : tables `delivery_notes` et `delivery_note_lines` ; adresse de livraison
facultative des tiers ; adresse de livraison figée sur la facture (mention de la réforme de la facturation
électronique).

Revision ID: f1b3d5e7a9c2
Revises: e6a8c0d2f4b7
Create Date: 2026-12-02 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'f1b3d5e7a9c2'
down_revision = 'e6a8c0d2f4b7'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'delivery_notes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False, server_default='draft'),
        sa.Column('number', sa.String(length=40), nullable=True),
        sa.Column('series_year', sa.Integer(), nullable=True),
        sa.Column('series_seq', sa.Integer(), nullable=True),
        sa.Column('entity_id', sa.Integer(), nullable=False),
        sa.Column('delivered_on', sa.Date(), nullable=False),
        sa.Column('delivery_address', sa.Text(), nullable=True),
        sa.Column('mode', sa.String(length=8), nullable=False, server_default='own'),
        sa.Column('carrier_name', sa.String(length=200), nullable=True),
        sa.Column('customer_reference', sa.String(length=100), nullable=True),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('show_prices', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('invoice_id', sa.Integer(), nullable=True),
        sa.Column('canceled_reason', sa.Text(), nullable=True),
        sa.Column('copied_from_id', sa.Integer(), nullable=True),
        sa.Column('pdf_path', sa.String(length=300), nullable=True),
        sa.Column('source', sa.String(length=10), nullable=False, server_default='app'),
        sa.Column('external_ref', sa.String(length=40), nullable=True),
        sa.Column('delivered_at', sa.DateTime(), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['entity_id'], ['entities.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['invoice_id'], ['sales.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['copied_from_id'], ['delivery_notes.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('number'),
    )
    op.create_index('ix_delivery_notes_delivered_on', 'delivery_notes', ['delivered_on'])
    op.create_index('ix_delivery_notes_status_invoice', 'delivery_notes', ['status', 'invoice_id'])
    op.create_index('ix_delivery_notes_entity_date', 'delivery_notes', ['entity_id', 'delivered_on'])
    op.create_table(
        'delivery_note_lines',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('note_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('product_id', sa.Integer(), nullable=True),
        sa.Column('label', sa.String(length=300), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('quantity_milli', sa.Integer(), nullable=False, server_default='1000'),
        sa.Column('unit', sa.String(length=20), nullable=True),
        sa.Column('unit_price_cents', sa.Integer(), nullable=True),
        sa.Column('order_line_id', sa.Integer(), nullable=True),
        sa.Column('invoice_line_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['note_id'], ['delivery_notes.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['order_line_id'], ['sale_lines.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['invoice_line_id'], ['sale_lines.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_delivery_note_lines_note_id', 'delivery_note_lines', ['note_id'])
    op.create_index('ix_delivery_note_lines_order_line_id', 'delivery_note_lines', ['order_line_id'])
    op.create_index('ix_delivery_note_lines_invoice_line_id', 'delivery_note_lines', ['invoice_line_id'])
    with op.batch_alter_table('entities') as batch:
        batch.add_column(sa.Column('delivery_line1', sa.String(length=200), nullable=True))
        batch.add_column(sa.Column('delivery_line2', sa.String(length=200), nullable=True))
        batch.add_column(sa.Column('delivery_postal_code', sa.String(length=10), nullable=True))
        batch.add_column(sa.Column('delivery_city', sa.String(length=100), nullable=True))
    with op.batch_alter_table('sales') as batch:
        batch.add_column(sa.Column('delivery_address', sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table('sales') as batch:
        batch.drop_column('delivery_address')
    with op.batch_alter_table('entities') as batch:
        batch.drop_column('delivery_city')
        batch.drop_column('delivery_postal_code')
        batch.drop_column('delivery_line2')
        batch.drop_column('delivery_line1')
    op.drop_table('delivery_note_lines')
    op.drop_table('delivery_notes')
