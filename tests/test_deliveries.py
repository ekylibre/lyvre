"""Livraisons clients, lot L1 (claudedocs/design_livraisons.md) : bons de livraison (saisie, validation `BL-`
sans trou, annulation, correction), facturation de 1 à n bons (même client, même mois, regroupement, prix du
catalogue), écran « À facturer », « Facturer le mois », liens facture ↔ bons (suppression, retrait, avoir)."""
from datetime import date, timedelta

import pytest

from app.extensions import db
from app.models import Account, DeliveryNote, Entity, FiscalYear, Instance, Product, Sale, SaleCounter
from app.services import delivery_notes, organization

API = "/api/v1/delivery-notes"
TODAY = date.today()
FIRST = TODAY.replace(day=1)
PREVIOUS = FIRST - timedelta(days=1)          # dernier jour du mois précédent


@pytest.fixture()
def admin(app, login_as):
    client = login_as(is_admin=True)  # « user@example.org » reste libre pour un second compte
    org = organization.get()
    org.address_line1, org.postal_code, org.city, org.siren = "1 rue A", "63200", "Riom", "123456789"
    instance = Instance.query.filter_by(slug="test").one()
    instance.has_deliveries = True
    account = Account(code="701", label="Ventes de produits finis", account_type="PRODUIT")
    db.session.add_all([
        Account(code="411", label="Clients", account_type="TIERS", is_header=True), account,
        FiscalYear(label="An", start_date=date(PREVIOUS.year, 1, 1), end_date=date(TODAY.year, 12, 31)),
        Entity(name="Magasin Riom", entity_type="CLIENT", address_line1="2 av X", postal_code="63200", city="Riom",
               siret="98765432100012", delivery_line1="Quai 3", delivery_postal_code="63200", delivery_city="Riom"),
        Entity(name="Épicerie Volvic", entity_type="CLIENT", address_line1="5 rue Y", postal_code="63530",
               city="Volvic", siret="11122233300014"),
    ])
    db.session.flush()
    db.session.add_all([
        Product(name="Yaourt nature", kind="sale", unit="pot", sale_price_cents=80, sale_account_id=account.id,
                nature="goods"),
        Product(name="Tomme", kind="sale", unit="kg", sale_price_cents=1850, sale_account_id=account.id, nature="goods"),
    ])
    db.session.commit()
    return client


def _ids():
    shop = Entity.query.filter_by(name="Magasin Riom").one().id
    other = Entity.query.filter_by(name="Épicerie Volvic").one().id
    yogurt = Product.query.filter_by(name="Yaourt nature").one().id
    cheese = Product.query.filter_by(name="Tomme").one().id
    return shop, other, yogurt, cheese


def _note(admin, entity_id, day=TODAY, lines=None, deliver=True, **extra):
    _, _, yogurt, cheese = _ids()
    lines = lines or [{"product_id": yogurt, "quantity": "24"}, {"product_id": cheese, "quantity": "2,5"}]
    resp = admin.post(API, json={"entity_id": entity_id, "delivered_on": day.isoformat(), "lines": lines, **extra})
    assert resp.status_code == 201, resp.get_json()
    item = resp.get_json()["item"]
    if deliver:
        resp = admin.post(f"{API}/{item['id']}/deliver")
        assert resp.status_code == 200, resp.get_json()
        item = resp.get_json()["item"]
    return item


def test_module_disabled(app, login_as):
    client = login_as(role="admin")
    assert client.get(API).status_code == 404
    assert "deliveries" not in str(client.get("/api/v1/session").get_json()["nav"])


def test_note_lifecycle(admin):
    shop, *_ = _ids()
    draft = _note(admin, shop, deliver=False)
    assert draft["status"] == "draft" and draft["number"] is None
    assert draft["lines"][0]["label"] == "Yaourt nature" and draft["lines"][0]["unit"] == "pot"
    # Brouillon modifiable.
    resp = admin.patch(f"{API}/{draft['id']}", json={"entity_id": shop, "lines": [{"label": "Beurre", "quantity": "3"}]})
    assert resp.status_code == 200 and resp.get_json()["item"]["lines"][0]["label"] == "Beurre"
    item = admin.post(f"{API}/{draft['id']}/deliver").get_json()["item"]
    assert item["number"] == f"BL-{TODAY.year}-0001" and item["status"] == "delivered"
    assert item["address"]["address_line1"] == "Quai 3"  # adresse de livraison du client, figée
    note = db.session.get(DeliveryNote, item["id"])
    assert delivery_notes.pdf_file(note) is not None
    assert admin.get(f"{API}/{item['id']}/pdf").data.startswith(b"%PDF")
    # Livré : ni modification ni suppression.
    assert admin.patch(f"{API}/{item['id']}", json={"entity_id": shop, "lines": []}).status_code == 409
    assert admin.delete(f"{API}/{item['id']}").status_code == 409
    # Reprendre le dernier bon du client.
    last = admin.get(f"{API}/last?entity_id={shop}").get_json()["item"]
    assert last["id"] == item["id"]
    copy = admin.post(f"{API}/{item['id']}/copy").get_json()["item"]
    assert copy["status"] == "draft" and copy["lines"][0]["label"] == "Beurre"


def test_quantity_required_and_future_date(admin):
    shop, *_ = _ids()
    resp = admin.post(API, json={"entity_id": shop, "lines": [{"label": "Beurre"}]})
    assert resp.status_code == 422
    draft = _note(admin, shop, day=TODAY + timedelta(days=2), deliver=False)
    assert draft["deliver_problems"] and admin.post(f"{API}/{draft['id']}/deliver").status_code == 409


def test_no_gap_when_deliver_fails(admin, monkeypatch):
    shop, *_ = _ids()
    draft = _note(admin, shop, deliver=False)

    def boom(_note):
        raise RuntimeError("PDF")

    monkeypatch.setattr(delivery_notes, "store_pdf", boom)
    with pytest.raises(RuntimeError):
        admin.post(f"{API}/{draft['id']}/deliver")
    db.session.rollback()
    assert SaleCounter.query.filter_by(series="BL").count() == 0
    monkeypatch.undo()
    assert admin.post(f"{API}/{draft['id']}/deliver").get_json()["item"]["number"] == f"BL-{TODAY.year}-0001"


def test_invoice_two_notes(admin):
    shop, *_ = _ids()
    first = _note(admin, shop, day=FIRST, customer_reference="CMD-12")
    second = _note(admin, shop, lines=[{"label": "Beurre", "quantity": "3", "unit_price": "4,20"}])
    groups = admin.get(f"{API}/to-invoice").get_json()["items"]
    assert len(groups) == 1 and len(groups[0]["notes"]) == 2
    assert groups[0]["estimated_cents"] == 24 * 80 + 4625 + 1260  # yaourts et tomme au catalogue, beurre au prix du bon
    resp = admin.post(f"{API}/invoice", json={"ids": [first["id"], second["id"]]})
    assert resp.status_code == 201, resp.get_json()
    sale = db.session.get(Sale, resp.get_json()["item"]["id"])
    # 2 bons : une ligne par ligne de bon, avec la mention du bon.
    assert [l.label for l in sale.lines] == ["Yaourt nature", "Tomme", "Beurre"]
    assert sale.lines[0].description == f"{first['number']} du {FIRST:%d/%m/%Y}"
    assert [l.unit_price_cents for l in sale.lines] == [80, 1850, 420]           # catalogue, puis prix du bon
    assert sale.untaxed_cents == 24 * 80 + 4625 + 1260 and sale.operation_type == "goods"
    assert sale.purchase_order == "CMD-12" and sale.delivery_address  # quai ≠ adresse de facturation
    detail = admin.get(f"/api/v1/sales/{sale.id}").get_json()["item"]
    assert [n["number"] for n in detail["delivery_notes"]] == [first["number"], second["number"]]
    assert admin.get(f"{API}/{first['id']}").get_json()["item"]["status"] == "invoicing"
    assert admin.get(f"{API}/to-invoice").get_json()["items"] == []
    # Un bon facturé ne se refacture pas et ne s'annule pas.
    assert admin.post(f"{API}/invoice", json={"ids": [first["id"]]}).status_code == 409
    assert admin.post(f"{API}/{first['id']}/cancel", json={"reason": "erreur"}).status_code == 409
    # Émission : facture ordinaire, mention des bons au PDF.
    resp = admin.post(f"/api/v1/sales/{sale.id}/issue")
    assert resp.status_code == 200, resp.get_json()
    assert admin.get(f"{API}/{first['id']}").get_json()["item"]["status"] == "invoiced"
    from app.services import sale_documents
    html = sale_documents.render_html(db.session.get(Sale, sale.id))
    assert f"{first['number']} du" in html and "Adresse de livraison" in html


def test_grouped_and_release(admin):
    shop, *_ = _ids()
    notes = [_note(admin, shop, day=FIRST) for _ in range(4)]
    sale_id = admin.post(f"{API}/invoice", json={"ids": [n["id"] for n in notes]}).get_json()["item"]["id"]
    sale = db.session.get(Sale, sale_id)
    # 4 bons (> 3) : regroupé par produit et prix.
    assert [(l.label, l.quantity_milli) for l in sale.lines] == [("Yaourt nature", 96000), ("Tomme", 10000)]
    resp = admin.post(f"/api/v1/sales/{sale_id}/release-note", json={"note_id": notes[0]["id"]})
    assert resp.status_code == 200, resp.get_json()
    db.session.expire_all()
    sale = db.session.get(Sale, sale_id)
    assert [(l.label, l.quantity_milli) for l in sale.lines] == [("Yaourt nature", 72000), ("Tomme", 7500)]
    assert sale.untaxed_cents == 3 * (24 * 80 + 4625)
    assert admin.get(f"{API}/{notes[0]['id']}").get_json()["item"]["status"] == "delivered"


def test_delete_draft_invoice_releases_notes(admin):
    shop, *_ = _ids()
    note = _note(admin, shop)
    sale_id = admin.post(f"{API}/invoice", json={"ids": [note["id"]]}).get_json()["item"]["id"]
    # Formulaire de la facture : les lignes sont réécrites, le bon reste lié.
    detail = admin.get(f"/api/v1/sales/{sale_id}").get_json()["item"]
    resp = admin.patch(f"/api/v1/sales/{sale_id}", json={**detail, "entity_id": shop, "lines": detail["lines"]})
    assert resp.status_code == 200, resp.get_json()
    assert admin.get(f"{API}/{note['id']}").get_json()["item"]["status"] == "invoicing"
    assert admin.delete(f"/api/v1/sales/{sale_id}").status_code == 200
    assert admin.get(f"{API}/{note['id']}").get_json()["item"]["status"] == "delivered"


def test_refusals(admin):
    shop, other, *_ = _ids()
    a = _note(admin, shop, day=PREVIOUS)
    b = _note(admin, shop, day=FIRST)
    c = _note(admin, other, day=FIRST)
    resp = admin.post(f"{API}/invoice", json={"ids": [a["id"], b["id"]]})
    error = resp.get_json()["error"]
    assert resp.status_code == 409 and error["code"] == "split_required"
    assert [s["ids"] for s in error["split"]] == [[a["id"]], [b["id"]]]
    assert admin.post(f"{API}/invoice", json={"ids": [b["id"], c["id"]]}).status_code == 409
    draft = _note(admin, shop, deliver=False)
    assert admin.post(f"{API}/invoice", json={"ids": [draft["id"]]}).status_code == 409


def test_missing_price_blocks_issue(admin):
    shop, *_ = _ids()
    note = _note(admin, shop, lines=[{"label": "Œufs", "quantity": "30"}])
    resp = admin.post(f"{API}/invoice", json={"ids": [note["id"]]})
    assert any("Prix manquant" in n["message"] for n in resp.get_json()["notices"])
    sale_id = resp.get_json()["item"]["id"]
    problems = admin.get(f"/api/v1/sales/{sale_id}").get_json()["item"]["issue_problems"]
    assert any("Prix manquant" in p for p in problems)


def test_bill_month_and_credit_note(admin):
    shop, other, *_ = _ids()
    _note(admin, shop, day=PREVIOUS)
    _note(admin, shop, day=PREVIOUS)
    _note(admin, other, day=PREVIOUS)
    current = _note(admin, other, day=TODAY)
    resp = admin.post(f"{API}/bill-month", json={"month": f"{PREVIOUS:%Y-%m}"})
    assert resp.status_code == 200, resp.get_json()
    assert sorted(i["client"] for i in resp.get_json()["items"]) == ["Magasin Riom", "Épicerie Volvic"]
    remaining = admin.get(f"{API}/to-invoice").get_json()["items"]
    assert [n["id"] for g in remaining for n in g["notes"]] == [current["id"]]
    # Avoir sur une facture émise : les bons restent facturés (D8).
    sale_id = next(i["id"] for i in resp.get_json()["items"] if i["client"] == "Magasin Riom")
    assert admin.post(f"/api/v1/sales/{sale_id}/issue").status_code == 200
    credit = admin.post(f"/api/v1/sales/{sale_id}/credit-note", json={"reason": "Retour"}).get_json()["item"]
    admin.post(f"/api/v1/sales/{credit['id']}/issue")
    assert all(n.invoice_id == sale_id for n in DeliveryNote.query.filter_by(entity_id=shop))


def test_cancel_and_correct(admin):
    shop, *_ = _ids()
    note = _note(admin, shop)
    assert admin.post(f"{API}/{note['id']}/cancel", json={}).status_code == 422
    resp = admin.post(f"{API}/{note['id']}/correct", json={"reason": "Quantité fausse"})
    assert resp.status_code == 201
    copy = resp.get_json()["item"]
    assert copy["status"] == "draft" and copy["copied_from_id"] == note["id"]
    old = admin.get(f"{API}/{note['id']}").get_json()["item"]
    assert old["status"] == "canceled" and old["canceled_reason"] == "Quantité fausse"
    assert admin.get(f"{API}/{note['id']}/pdf").data.startswith(b"%PDF")
    # Le numéro annulé n'est pas réutilisé.
    assert admin.post(f"{API}/{copy['id']}/deliver").get_json()["item"]["number"] == f"BL-{TODAY.year}-0002"


def test_accountant_read_only(app, admin, login_as):
    shop, *_ = _ids()
    _note(admin, shop)
    accountant = login_as(role="accountant")
    assert accountant.get(API).status_code == 200
    assert accountant.post(API, json={"entity_id": shop, "lines": [{"label": "X", "quantity": "1"}]}).status_code == 403
