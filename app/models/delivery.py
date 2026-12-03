"""Bons de livraison clients (lot L1, claudedocs/design_livraisons.md § 2.2).

Un bon note ce qui part chez le client, sans prix obligatoire ni écriture comptable. États stockés :
brouillon (`draft`), livré (`delivered`, numéroté `BL-AAAA-NNNN`, figé), annulé (`canceled`).
« En facturation » et « Facturé » se lisent de la facture liée (`invoice_id`, brouillon ou émise, C5).
Une facture reprend 1 à n bons d'un même client et d'un même mois civil (`delivery_invoicing`)."""
import json
from datetime import datetime

from app.extensions import db

STATUSES = ("draft", "delivered", "canceled")
MODES = {"own": "Par nos soins", "carrier": "Par un transporteur"}


class DeliveryNote(db.Model):
    __tablename__ = "delivery_notes"
    __table_args__ = (db.Index("ix_delivery_notes_status_invoice", "status", "invoice_id"),
                      db.Index("ix_delivery_notes_entity_date", "entity_id", "delivered_on"))

    id = db.Column(db.Integer, primary_key=True)
    status = db.Column(db.String(10), nullable=False, default="draft")
    number = db.Column(db.String(40), unique=True)
    series_year = db.Column(db.Integer)
    series_seq = db.Column(db.Integer)
    entity_id = db.Column(db.Integer, db.ForeignKey("entities.id", ondelete="RESTRICT"), nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey("sales.id", ondelete="SET NULL"), index=True)   # lot L2
    delivered_on = db.Column(db.Date, nullable=False, index=True)
    delivery_address = db.Column(db.Text)          # JSON figé à la validation
    mode = db.Column(db.String(8), nullable=False, default="own")
    carrier_name = db.Column(db.String(200))
    customer_reference = db.Column(db.String(100))
    note = db.Column(db.Text)
    show_prices = db.Column(db.Boolean, nullable=False, default=False)
    invoice_id = db.Column(db.Integer, db.ForeignKey("sales.id", ondelete="SET NULL"))
    canceled_reason = db.Column(db.Text)
    copied_from_id = db.Column(db.Integer, db.ForeignKey("delivery_notes.id", ondelete="SET NULL"))
    pdf_path = db.Column(db.String(300))
    source = db.Column(db.String(10), nullable=False, default="app")      # app | ekylibre
    external_ref = db.Column(db.String(40))
    delivered_at = db.Column(db.DateTime)
    created_by_id = db.Column(db.Integer)                                 # utilisateur (base méta)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    entity = db.relationship("Entity")
    invoice = db.relationship("Sale", foreign_keys=[invoice_id])
    order = db.relationship("Sale", foreign_keys=[order_id])
    lines = db.relationship("DeliveryNoteLine", back_populates="note", cascade="all, delete-orphan",
                            order_by="DeliveryNoteLine.position")
    emails = db.relationship("SaleEmail", cascade="all, delete-orphan", order_by="SaleEmail.sent_at.desc()")  # lot L4

    @property
    def address(self) -> dict:
        """Adresse de livraison : figée à la validation, sinon celle du client."""
        if self.delivery_address:
            return json.loads(self.delivery_address)
        from app.services.delivery_notes import address_of
        return address_of(self.entity)

    def __repr__(self):
        return f"<DeliveryNote {self.number or self.id}>"


class DeliveryNoteLine(db.Model):
    __tablename__ = "delivery_note_lines"

    id = db.Column(db.Integer, primary_key=True)
    note_id = db.Column(db.Integer, db.ForeignKey("delivery_notes.id", ondelete="CASCADE"), nullable=False, index=True)
    position = db.Column(db.Integer, nullable=False, default=0)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="SET NULL"))
    label = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text)
    quantity_milli = db.Column(db.Integer, nullable=False, default=1000)
    unit = db.Column(db.String(20))
    unit_price_cents = db.Column(db.Integer)                              # facultatif
    order_line_id = db.Column(db.Integer, db.ForeignKey("sale_lines.id", ondelete="SET NULL"), index=True)  # lot L2
    invoice_line_id = db.Column(db.Integer, db.ForeignKey("sale_lines.id", ondelete="SET NULL"), index=True)

    note = db.relationship("DeliveryNote", back_populates="lines")
    product = db.relationship("Product")
    order_line = db.relationship("SaleLine", foreign_keys=[order_line_id])
