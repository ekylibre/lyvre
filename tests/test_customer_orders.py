"""Commandes clients, lot L2 (claudedocs/design_livraisons.md § 3.2) : saisie, confirmation `C-` sans trou, devis →
commande, préparer la livraison (reste à livrer), livraisons partielles, état calculé, annulation d'un bon,
solde, annulation, facturation des bons (prix de la commande, commande d'origine), commandes à livrer et commandé
non livré ; une commande n'est ni émise ni listée avec les factures."""
from datetime import date, timedelta

import pytest

from app.extensions import db
from app.models import DeliveryNote, Sale, SaleCounter
from app.services import customer_orders

from test_deliveries import TODAY, _ids, admin  # noqa: F401  (fixture du lot L1)

API = "/api/v1/customer-orders"
NOTES = "/api/v1/delivery-notes"


def _order(client, confirm=True, requested=None, **extra):
    shop, _, yogurt, cheese = _ids()
    body = {"entity_id": shop, "issue_date": TODAY.isoformat(), "purchase_order": "CMD-77",
            "requested_date": (requested or TODAY + timedelta(days=3)).isoformat(),
            "lines": [{"product_id": yogurt, "label": "Yaourt nature", "quantity": "100", "unit_price": "0,75", "unit": "pot"},
                      {"product_id": cheese, "label": "Tomme", "quantity": "10", "unit_price": "18", "unit": "kg"}], **extra}
    resp = client.post(API, json=body)
    assert resp.status_code == 201, resp.get_json()
    item = resp.get_json()["item"]
    if confirm:
        resp = client.post(f"{API}/{item['id']}/confirm")
        assert resp.status_code == 200, resp.get_json()
        item = resp.get_json()["item"]
    return item


def _prepare(client, order_id):
    resp = client.post(f"{API}/{order_id}/prepare-delivery")
    assert resp.status_code == 201, resp.get_json()
    return client.get(f"{NOTES}/{resp.get_json()['item']['id']}").get_json()["item"]


def _deliver(client, note, quantities=None):
    if quantities is not None:
        lines = [{**l, "quantity": q} for l, q in zip(note["lines"], quantities)]
        resp = client.patch(f"{NOTES}/{note['id']}", json={"entity_id": note["client"]["id"], "delivered_on": note["delivered_on"],
                                                            "customer_reference": note["customer_reference"], "lines": lines})
        assert resp.status_code == 200, resp.get_json()
    resp = client.post(f"{NOTES}/{note['id']}/deliver")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["item"]


def test_confirm_and_numbering(admin):
    draft = _order(admin, confirm=False)
    assert draft["status"] == "draft" and draft["number"] is None and draft["requested_date"]
    order = admin.post(f"{API}/{draft['id']}/confirm").get_json()["item"]
    assert order["number"] == f"C-{TODAY.year}-0001" and order["status"] == "confirmed"
    assert admin.get(order["pdf_url"]).data.startswith(b"%PDF")
    # Ni émise comme une facture, ni listée avec les ventes.
    assert admin.post(f"/api/v1/sales/{order['id']}/issue").status_code == 409
    assert all(s["kind"] != "order" for s in admin.get("/api/v1/sales").get_json()["items"])
    assert admin.delete(f"{API}/{order['id']}").status_code == 409


def test_no_gap_when_confirm_fails(admin, monkeypatch):
    draft = _order(admin, confirm=False)

    def boom(_order):
        raise RuntimeError("PDF")

    monkeypatch.setattr(customer_orders, "_store_pdf", boom)
    with pytest.raises(RuntimeError):
        admin.post(f"{API}/{draft['id']}/confirm")
    db.session.rollback()
    assert SaleCounter.query.filter_by(series="C").count() == 0


def test_partial_deliveries_and_invoice(admin):
    order = _order(admin)
    note = _prepare(admin, order["id"])
    assert [l["quantity"] for l in note["lines"]] == ["100", "10"]
    assert note["order"]["number"] == order["number"] and note["customer_reference"] == "CMD-77"
    # 1re livraison partielle : 60 yaourts et 4 kg.
    first = _deliver(admin, note, ["60", "4"])
    detail = admin.get(f"{API}/{order['id']}").get_json()["item"]
    assert detail["status"] == "partially_delivered"
    assert [(l["delivered"], l["remaining"]) for l in detail["lines"]] == [("60", "40"), ("4", "6")]
    # 2e livraison : le reste.
    second = _prepare(admin, order["id"])
    assert [l["quantity"] for l in second["lines"]] == ["40", "6"]
    _deliver(admin, second)
    assert admin.get(f"{API}/{order['id']}").get_json()["item"]["status"] == "delivered"
    assert admin.post(f"{API}/{order['id']}/prepare-delivery").status_code == 409
    # Facture des deux bons : prix de la commande (pas du catalogue), commande d'origine.
    sale_id = admin.post(f"{NOTES}/invoice", json={"ids": [first["id"], second["id"]]}).get_json()["item"]["id"]
    sale = db.session.get(Sale, sale_id)
    assert {l.unit_price_cents for l in sale.lines} == {75, 1800}
    assert sale.untaxed_cents == 100 * 75 + 10 * 1800 and sale.order_id == order["id"] and sale.purchase_order == "CMD-77"
    assert admin.get(f"/api/v1/sales/{sale_id}").get_json()["item"]["order"]["number"] == order["number"]


def test_canceled_note_gives_back_quantities(admin):
    order = _order(admin)
    note = _deliver(admin, _prepare(admin, order["id"]), ["30", "10"])
    assert admin.get(f"{API}/{order['id']}").get_json()["item"]["lines"][0]["remaining"] == "70"
    # Correction : le bon est annulé, la copie reste liée à la commande.
    copy = admin.post(f"{NOTES}/{note['id']}/correct", json={"reason": "30 → 35"}).get_json()["item"]
    assert copy["order"]["id"] == order["id"] and all(l["order_line_id"] for l in copy["lines"])
    assert admin.get(f"{API}/{order['id']}").get_json()["item"]["lines"][0]["remaining"] == "100"
    _deliver(admin, copy, ["35", "10"])
    lines = admin.get(f"{API}/{order['id']}").get_json()["item"]["lines"]
    assert [l["remaining"] for l in lines] == ["65", "0"]


def test_close_cancel_and_update(admin):
    order = _order(admin)
    # Modifiable tant que rien n'est livré.
    detail = admin.get(f"{API}/{order['id']}").get_json()["item"]
    lines = [{k: l[k] for k in ("product_id", "label", "quantity", "unit", "unit_price")} for l in detail["lines"]]
    lines[0]["quantity"] = "120"
    resp = admin.patch(f"{API}/{order['id']}", json={"entity_id": detail["client"]["id"], "lines": lines,
                                                     "requested_date": detail["requested_date"]})
    assert resp.status_code == 200 and resp.get_json()["item"]["lines"][0]["remaining"] == "120"
    assert resp.get_json()["item"]["number"] == order["number"]
    _deliver(admin, _prepare(admin, order["id"]), ["20", "0,5"])
    assert admin.patch(f"{API}/{order['id']}", json={"entity_id": detail["client"]["id"], "lines": lines}).status_code == 409
    assert admin.post(f"{API}/{order['id']}/cancel", json={"reason": "x"}).status_code == 409
    assert admin.post(f"{API}/{order['id']}/close", json={}).status_code == 422
    closed = admin.post(f"{API}/{order['id']}/close", json={"reason": "Fin de saison"}).get_json()["item"]
    assert closed["status"] == "closed" and closed["closed_reason"] == "Fin de saison"
    assert admin.post(f"{API}/{order['id']}/prepare-delivery").status_code == 409
    # Annulation d'une commande sans livraison : son bon brouillon perd le lien.
    other = _order(admin)
    draft_note = _prepare(admin, other["id"])
    assert admin.post(f"{API}/{other['id']}/cancel", json={"reason": "Client absent"}).status_code == 200
    assert db.session.get(DeliveryNote, draft_note["id"]).order_id is None


def test_quote_to_order(admin):
    shop, *_ = _ids()
    quote = admin.post("/api/v1/sales", json={"kind": "quote", "entity_id": shop, "issue_date": TODAY.isoformat(),
                                              "lines": [{"label": "Colis de viande", "quantity": "5", "unit_price": "60", "account_code": "701"}]}).get_json()["item"]
    assert admin.post(f"/api/v1/sales/{quote['id']}/to-order").status_code == 409  # brouillon de devis
    issued = admin.post(f"/api/v1/sales/{quote['id']}/issue")
    assert issued.status_code == 200, issued.get_json()
    resp = admin.post(f"/api/v1/sales/{quote['id']}/to-order")
    assert resp.status_code == 201, resp.get_json()
    order = resp.get_json()["item"]
    assert order["quote"]["id"] == quote["id"] and order["lines"][0]["label"] == "Colis de viande"
    q = admin.get(f"/api/v1/sales/{quote['id']}").get_json()["item"]
    assert q["status"] == "ordered" and q["orders"][0]["id"] == order["id"]
    assert admin.post(f"/api/v1/sales/{quote['id']}/quote-status", json={"status": "refused"}).status_code == 409
    # Brouillon de commande supprimé : le devis redevient accepté.
    assert admin.delete(f"{API}/{order['id']}").status_code == 200
    assert admin.get(f"/api/v1/sales/{quote['id']}").get_json()["item"]["status"] == "accepted"


def test_to_deliver_and_backlog(admin):
    late = _order(admin, requested=TODAY - timedelta(days=2), issue_date=(TODAY - timedelta(days=5)).isoformat())
    later = _order(admin, requested=TODAY + timedelta(days=10))
    _deliver(admin, _prepare(admin, later["id"]))
    body = admin.get(f"{API}/to-deliver").get_json()
    assert [o["id"] for o in body["items"]] == [late["id"]] and body["items"][0]["late"] is True
    week = (TODAY - timedelta(days=2))
    monday = (week - timedelta(days=week.weekday())).isoformat()
    assert {r["label"]: r["weeks"] for r in body["backlog"]} == {"Tomme": {monday: "10"}, "Yaourt nature": {monday: "100"}}
    shop, *_ = _ids()
    assert [o["id"] for o in admin.get(f"{API}/to-deliver?entity_id={shop}").get_json()["items"]] == [late["id"]]
    open_rows = admin.get(f"{API}?status=open").get_json()["items"]
    assert [o["id"] for o in open_rows] == [late["id"]]


def test_copy(admin):
    order = _order(admin)
    copy = admin.post(f"{API}/{order['id']}/copy").get_json()["item"]
    assert copy["status"] == "draft" and copy["number"] is None and len(copy["lines"]) == 2
    assert date.fromisoformat(copy["issue_date"]) == TODAY
