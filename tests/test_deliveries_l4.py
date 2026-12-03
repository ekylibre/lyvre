"""Livraisons, lot L4 (claudedocs/design_livraisons.md § 3.4, § 5, § 6) : factures à établir à la clôture (4181 /
70x / 44587), contrôle de clôture, signal du tableau de bord, envoi d'un bon par email, rôle livreur (liste blanche,
menu réduit, commandes permises, facturation refusée)."""
from datetime import timedelta

from app.extensions import db
from app.models import FiscalYear, InstanceMembership, Sale, SaleEmail, User
from app.services import closing, delivery_closing, membership_reminders

from test_deliveries import API, FIRST, PREVIOUS, TODAY, _ids, _note, admin  # noqa: F401  (fixture du lot L1)


class FakeSMTP:
    def __init__(self):
        self.sent = []

    def send_message(self, message):
        self.sent.append(message)

    def quit(self):
        pass


def _fy():
    return FiscalYear.query.one()


def test_accrual_at_closing(admin):
    shop, other, *_ = _ids()
    fy = _fy()
    fy.end_date = PREVIOUS            # exercice clos au dernier jour du mois précédent
    fy.vat_liable = True
    db.session.commit()
    pending = _note(admin, shop, day=PREVIOUS)                     # livré, non facturé : 24 × 0,80 + 2,5 × 18,50
    invoiced_after = _note(admin, other, day=PREVIOUS)             # facturé après la clôture : compté aussi
    sale_id = admin.post(f"{API}/invoice", json={"ids": [invoiced_after["id"]]}).get_json()["item"]["id"]
    later = _note(admin, shop, day=FIRST)                          # livré après la clôture : non compté
    data = admin.get(f"/api/v1/fiscal-years/{fy.id}/delivery-accrual").get_json()["item"]
    assert sorted(n["id"] for n in data["notes"]) == sorted([pending["id"], invoiced_after["id"]])
    assert later["id"] not in [n["id"] for n in data["notes"]]
    assert data["untaxed_cents"] == 2 * (24 * 80 + 4625) and data["accounts"] == [{"code": "701", "untaxed_cents": data["untaxed_cents"]}]
    assert data["vat_cents"] == 0  # produits du catalogue sans taux dans la fixture
    assert ("delivery_accrual" in [c.key for c in closing.checks(fy)])
    resp = admin.post(f"/api/v1/fiscal-years/{fy.id}/delivery-accrual")
    assert resp.status_code == 201, resp.get_json()
    entry = delivery_closing.accrual_entry(fy)
    lines = {l.account.code: (l.debit_cents, l.credit_cents) for l in entry.lines}
    assert lines == {"4181": (data["total_cents"], 0), "701": (0, data["untaxed_cents"])}
    assert entry.entry_date == PREVIOUS and entry in closing.inventory_entries(fy)
    assert "delivery_accrual" not in [c.key for c in closing.checks(fy)]
    assert admin.post(f"/api/v1/fiscal-years/{fy.id}/delivery-accrual").status_code == 409
    assert admin.delete(f"/api/v1/fiscal-years/{fy.id}/delivery-accrual").status_code == 200
    assert delivery_closing.accrual_entry(fy) is None
    assert db.session.get(Sale, sale_id) is not None


def test_accrual_with_vat(admin):
    from app.models import Product
    shop, *_ = _ids()
    fy = _fy()
    fy.vat_liable = True
    for p in Product.query:
        p.vat_rate_bp = 550
    db.session.commit()
    _note(admin, shop)
    data = admin.get(f"/api/v1/fiscal-years/{fy.id}/delivery-accrual").get_json()["item"]
    assert data["vat_cents"] == round((24 * 80 + 4625) * 0.055)
    admin.post(f"/api/v1/fiscal-years/{fy.id}/delivery-accrual")
    lines = {l.account.code: (l.debit_cents, l.credit_cents) for l in delivery_closing.accrual_entry(fy).lines}
    assert lines["44587"] == (0, data["vat_cents"]) and lines["4181"] == (data["total_cents"], 0)


def test_dashboard_signal(admin):
    shop, *_ = _ids()
    _note(admin, shop, day=TODAY - timedelta(days=40))
    body = admin.get("/api/v1/dashboard").get_json()
    assert body["deliveries"]["count"] == 1 and body["deliveries"]["estimated_cents"] == 24 * 80 + 4625


def test_send_note(admin, monkeypatch):
    shop, *_ = _ids()
    note = _note(admin, shop)
    fake = FakeSMTP()
    monkeypatch.setattr(membership_reminders, "_open_smtp", lambda settings, **kw: fake)
    assert admin.post(f"{API}/{note['id']}/send", json={}).status_code == 422  # client sans email
    resp = admin.post(f"{API}/{note['id']}/send", json={"to": ["achat@magasin.example"]})
    assert resp.status_code == 200, resp.get_json()
    assert fake.sent[0]["To"] == "achat@magasin.example" and note["number"] in fake.sent[0]["Subject"]
    assert resp.get_json()["item"]["emails"][0]["status"] == "sent"
    assert SaleEmail.query.filter_by(delivery_note_id=note["id"]).count() == 1


def _driver(app):
    from flask import g
    user = User(email="livreur@example.org")
    user.set_password("x")
    db.session.add(user)
    db.session.flush()
    db.session.add(InstanceMembership(user_id=user.id, instance_id=g.current_instance.id, role="delivery"))
    db.session.commit()
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user.id)
        sess["_fresh"] = True
        sess["instance_id"] = g.current_instance.id
    return client


def test_delivery_role(app, admin):
    shop, *_ = _ids()
    note = _note(admin, shop)
    order = admin.post("/api/v1/customer-orders", json={"entity_id": shop, "lines": [
        {"label": "Beurre", "quantity": "3", "unit_price": "4", "account_code": "701"}]}).get_json()["item"]
    driver = _driver(app)
    session = driver.get("/api/v1/session").get_json()
    assert session["permissions"] == {"write": True, "instance_admin": False, "scope": "delivery"}
    keys = str(session["nav"])
    assert "deliveries_list" in keys and "customer_orders" in keys and "deliveries_to_invoice" not in keys
    assert "accounting" not in keys and "sales_list" not in keys
    # Bons et commandes : permis.
    assert driver.get(API).status_code == 200
    new = driver.post(API, json={"entity_id": shop, "lines": [{"label": "Œufs", "quantity": "30"}]})
    assert new.status_code == 201
    assert driver.post(f"{API}/{new.get_json()['item']['id']}/deliver").status_code == 200
    assert driver.post(f"/api/v1/customer-orders/{order['id']}/confirm").status_code == 200
    assert driver.get(f"/api/v1/sales/{order['id']}/pdf").status_code == 200
    # Facturation, comptabilité, factures : refusées.
    refused = [driver.post(f"{API}/invoice", json={"ids": [note["id"]]}), driver.get(f"{API}/to-invoice"),
               driver.get("/api/v1/sales"), driver.get("/api/v1/dashboard"), driver.get("/api/v1/entries"),
               driver.post("/api/v1/delivery-notes/bill-month", json={"month": f"{TODAY:%Y-%m}"})]
    assert [r.status_code for r in refused] == [403] * len(refused)
    assert refused[0].get_json()["error"]["code"] == "delivery_scope"
    invoice = Sale(kind="invoice", status="draft", source="app", entity_id=shop, issue_date=TODAY)
    db.session.add(invoice)
    db.session.commit()
    assert driver.get(f"/api/v1/sales/{invoice.id}/pdf").status_code == 403


def test_role_offered_with_module(app, admin):
    from flask import g
    from app.services import instance_access
    assert "delivery" in [r["value"] for r in instance_access.role_options(g.current_instance)]
    g.current_instance.has_deliveries = False
    db.session.commit()
    assert "delivery" not in [r["value"] for r in instance_access.role_options(g.current_instance)]
