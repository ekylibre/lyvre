"""Synchronisations Odoo (caisse, factures clients) : tiers lus sur un Odoo 19.

Odoo 19 a retiré `mobile` de res.partner, et search_read échoue dès qu'un champ demandé n'existe pas.
"""
from app.extensions import db
from app.models import CustomerInvoice, Entity, Order
from app.services import odoo_invoice_sync, odoo_pos_sync

ODOO19_PARTNER_FIELDS = {"id", "name", "email", "phone"}
PARTNER = {"id": 7, "name": "Camille Exemple", "email": "camille@example.org", "phone": False}


class FakeOdoo19:
    """Client XML-RPC réduit : une page par modèle, refus des champs de tiers inconnus."""

    def __init__(self, rows):
        self.rows = {"res.partner": [PARTNER], **rows}

    def search_read(self, model, domain=None, fields=None, limit=None, offset=0, order=None):
        if model == "res.partner":
            unknown = set(fields) - ODOO19_PARTNER_FIELDS
            if unknown:
                raise ValueError(f"Invalid field {sorted(unknown)} on 'res.partner'")
        return [] if offset else self.rows.get(model, [])


def test_pos_sync_links_member_on_odoo19(session, monkeypatch):
    client = FakeOdoo19({
        "pos.order": [{"id": 1, "name": "Caisse/0001", "state": "done", "partner_id": [7, PARTNER["name"]],
                       "date_order": "2026-11-28 13:09:41", "amount_total": 10.0, "amount_paid": 10.0,
                       "lines": [11], "payment_ids": []}],
        "pos.order.line": [{"id": 11, "order_id": [1, "Caisse/0001"], "product_id": [3, "Adhésion"],
                            "full_product_name": "Adhésion", "qty": 1, "price_unit": 10.0,
                            "price_subtotal": 10.0, "price_subtotal_incl": 10.0}],
    })
    monkeypatch.setattr(odoo_pos_sync, "from_app_config", lambda: client)

    result = odoo_pos_sync.sync_pos_orders()

    assert (result["orders_imported"], result["entities_created"], result["members_flagged"]) == (1, 1, 1)
    entity = Entity.query.filter_by(email=PARTNER["email"]).one()
    db.session.refresh(entity)
    assert entity.is_member
    assert Order.query.one().entity_id == entity.id


def test_customer_invoice_sync_links_partner_on_odoo19(session, monkeypatch):
    client = FakeOdoo19({
        "account.move": [{"id": 1, "name": "FAC/2026/0001", "move_type": "out_invoice", "state": "posted",
                          "partner_id": [7, PARTNER["name"]], "invoice_date": "2026-11-28",
                          "amount_untaxed": 10.0, "amount_total": 10.0, "invoice_line_ids": []}],
    })
    monkeypatch.setattr(odoo_invoice_sync, "from_app_config", lambda: client)

    result = odoo_invoice_sync.sync_customer_invoices()

    assert (result["invoices_imported"], result["entities_created"]) == (1, 1)
    entity = Entity.query.filter_by(email=PARTNER["email"]).one()
    assert CustomerInvoice.query.one().entity_id == entity.id
