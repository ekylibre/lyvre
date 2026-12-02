"""Commandes permanentes, lot L3 (claudedocs/design_livraisons.md § 2.3) : récurrence `target_kind = order`,
fréquences hebdomadaires (jour de livraison), commandes préparées une semaine avant la livraison souhaitée, une
seule fois par période, à confirmer en lot ; les factures récurrentes ne changent pas."""
from datetime import date, timedelta

from app.extensions import db
from app.models import Recurrence, Sale
from app.services import recurrence

from test_deliveries import TODAY, _ids, admin  # noqa: F401  (fixture du lot L1)

API = "/api/v1/recurrences"


def _standing(client, frequency="weekly", weekday=None, start=TODAY, **extra):
    shop, _, yogurt, _ = _ids()
    body = {"target_kind": "order", "label": "Magasin Riom — mardi", "entity_id": shop, "frequency": frequency,
            "weekday": str(TODAY.weekday() if weekday is None else weekday), "start_date": start.isoformat(),
            "operation_type": "goods",
            "lines": [{"product_id": yogurt, "label": "Yaourt nature", "quantity": "48", "unit_price": "0,75",
                       "account_code": "701"}], **extra}
    resp = client.post(API, json=body)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["item"]


def test_weekly_orders_prepared_ahead(admin):
    rec = _standing(admin)
    assert rec["target_kind"] == "order" and rec["next_date"] == TODAY.isoformat() and rec["weekday_label"]
    due = admin.get("/api/v1/customer-orders/due").get_json()
    # Livraisons d'aujourd'hui et de dans 7 jours (horizon d'une semaine) : deux commandes à confirmer.
    assert due["meta"]["prepared"] == 2
    assert [o["requested_date"] for o in due["items"]] == [TODAY.isoformat(), (TODAY + timedelta(days=7)).isoformat()]
    assert all(o["status"] == "draft" for o in due["items"])
    # Une seule fois par période.
    assert admin.get("/api/v1/customer-orders/due").get_json()["meta"]["prepared"] == 0
    assert db.session.get(Recurrence, rec["id"]).next_date == TODAY + timedelta(days=14)
    # Pas mêlées aux factures récurrentes.
    assert admin.get("/api/v1/sales/due").get_json()["items"] == []
    assert admin.get(API).get_json()["items"] == []
    assert [r["id"] for r in admin.get(f"{API}?target=order").get_json()["items"]] == [rec["id"]]
    # Confirmation en lot.
    ids = [o["id"] for o in due["items"]]
    resp = admin.post("/api/v1/customer-orders/confirm-batch", json={"ids": ids})
    assert "2 commande(s) confirmée(s)." in resp.get_json()["notices"][0]["message"]
    numbers = sorted(db.session.get(Sale, i).number for i in ids)
    assert numbers == [f"C-{TODAY.year}-0001", f"C-{TODAY.year}-0002"]
    detail = admin.get(f"/api/v1/customer-orders/{ids[0]}").get_json()["item"]
    assert detail["recurrence"]["id"] == rec["id"] and detail["lines"][0]["remaining"] == "48"


def test_biweekly_and_weekday(admin):
    weekday = (TODAY.weekday() - 1) % 7  # jour de livraison : celui d'hier, donc dans 6 jours
    rec = _standing(admin, frequency="biweekly", weekday=weekday)
    first = TODAY + timedelta(days=(weekday - TODAY.weekday()) % 7)
    assert rec["next_date"] == first.isoformat()
    recurrence.prepare_due(today=TODAY)
    orders = Sale.query.filter_by(kind="order", recurrence_id=rec["id"]).order_by(Sale.requested_date).all()
    assert [o.requested_date for o in orders] == [first]  # la suivante est à 14 jours, hors horizon
    assert db.session.get(Recurrence, rec["id"]).next_date == first + timedelta(days=14)


def test_monthly_standing_order(admin):
    rec = _standing(admin, frequency="monthly", due_day="5", start=date(TODAY.year, TODAY.month, 1) + timedelta(days=40))
    assert date.fromisoformat(rec["next_date"]).day == 5
    assert rec["weekday"] is None


def test_validation(admin):
    shop, *_ = _ids()
    # Hebdomadaire : réservé aux commandes permanentes, jour de livraison obligatoire.
    resp = admin.post(API, json={"label": "Abonnement", "entity_id": shop, "frequency": "weekly", "weekday": "1",
                                 "lines": [{"label": "X", "quantity": "1", "unit_price": "10", "account_code": "701"}]})
    assert resp.status_code == 422 and resp.get_json()["error"]["fields"] == {"frequency": resp.get_json()["error"]["message"]}
    resp = admin.post(API, json={"target_kind": "order", "label": "Sans jour", "entity_id": shop, "frequency": "weekly",
                                 "lines": [{"label": "X", "quantity": "1", "unit_price": "10", "account_code": "701"}]})
    assert resp.status_code == 422
    meta = admin.get(API).get_json()["meta"]
    assert "weekly" not in [f["value"] for f in meta["frequencies"]]
    assert "weekly" in [f["value"] for f in admin.get(f"{API}?target=order").get_json()["meta"]["frequencies"]]


def test_issue_batch_ignores_orders(admin):
    _standing(admin)
    admin.get("/api/v1/customer-orders/due")
    ids = [o.id for o in Sale.query.filter_by(kind="order")]
    result = admin.post("/api/v1/sales/issue-batch", json={"ids": ids}).get_json()
    assert all(o.status == "draft" and o.number is None for o in Sale.query.filter_by(kind="order"))
    assert result is not None
