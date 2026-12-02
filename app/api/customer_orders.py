"""Commandes clients, lot L2 (claudedocs/design_livraisons.md § 8). Chemins `/customer-orders` (C12) : `/orders`
est celui des commandes du point de vente Odoo.

Brouillon (saisie, copie, depuis un devis), confirmation (`C-AAAA-NNNN`, accusé de commande), modification tant
que rien n'est livré, préparer la livraison (bon brouillon du reste à livrer), solde, annulation, commandes à livrer
et commandé non livré par produit et semaine. Module Livraisons requis (`Instance.has_deliveries`)."""
import json
from contextlib import contextmanager

from flask import jsonify, request
from flask_login import current_user

from app.extensions import db
from app.models import Entity, Recurrence, Sale
from app.models.sale import ORDER_STATUS_LABELS
from app.services import customer_orders, sale_documents, sale_issue
from app.services.sale_entry import SaleError

from . import ApiError, bp, get_or_404, invalid, json_body, notice
from .deliveries import _require_module, note_row
from .sales import _iso, _line

PREFIX = "/customer-orders"


@contextmanager
def _errors():
    _require_module()
    try:
        yield
    except SaleError as exc:
        db.session.rollback()
        if exc.status == 422:
            raise invalid(exc.message, exc.field) from None
        raise ApiError("conflict" if exc.status == 409 else "not_found", exc.message, status=exc.status) from None


def _order(order_id) -> Sale:
    _require_module()
    order = get_or_404(Sale, order_id, "Commande introuvable.")
    if order.kind != "order":
        raise ApiError("not_found", "Commande introuvable.", status=404)
    return order


def order_row(o: Sale) -> dict:
    status = customer_orders.display_status(o)
    return {"id": o.id, "number": o.number, "status": status, "status_label": ORDER_STATUS_LABELS.get(status, status),
            "client": {"id": o.entity_id, "name": o.entity.name}, "issue_date": _iso(o.issue_date),
            "requested_date": _iso(o.requested_date), "late": customer_orders.is_late(o),
            "purchase_order": o.purchase_order or "", "untaxed_cents": o.untaxed_cents, "total_cents": o.total_cents,
            "lines_count": len(o.lines)}


def order_detail(o: Sale) -> dict:
    delivered = customer_orders.delivered_by_line(o)
    quote = db.session.get(Sale, o.quote_id) if o.quote_id else None
    return {**order_row(o), "client": {**o.client, "id": o.entity_id},
            "lines": [{**_line(l), "ordered": sale_documents._qty(l.quantity_milli),
                       "delivered": sale_documents._qty(delivered.get(l.id, 0)),
                       "remaining": sale_documents._qty(max(l.quantity_milli - delivered.get(l.id, 0), 0)),
                       "remaining_milli": max(l.quantity_milli - delivered.get(l.id, 0), 0)} for l in o.lines],
            "header": o.header or "", "terms": o.terms or "", "footer": o.footer or "", "vat_mode": o.vat_mode,
            "operation_type": o.operation_type, "closed_reason": o.closed_reason,
            "delivery_address": json.loads(o.delivery_address) if o.delivery_address else None,
            "quote": {"id": quote.id, "number": quote.number} if quote else None,
            "recurrence": ({"id": o.recurrence_id, "label": db.session.get(Recurrence, o.recurrence_id).label}
                           if o.recurrence_id and db.session.get(Recurrence, o.recurrence_id) else None),
            "notes": [note_row(n) for n in customer_orders.notes_of(o)],
            "confirm_problems": customer_orders.confirm_problems(o) if o.status == "draft" else [],
            "recipients": sale_issue.recipients_of(o),
            "pdf_url": f"/api/v1/sales/{o.id}/pdf"}


# ------------------------------------------------------------------ liste

@bp.route(PREFIX)
def customer_orders_list():
    _require_module()
    args = request.args
    query = Sale.query.filter(Sale.kind == "order")
    status = args.get("status")
    if status in ("draft", "closed", "canceled"):
        query = query.filter(Sale.status == status)
    elif status in ("confirmed", "partially_delivered", "delivered", "open"):
        query = query.filter(Sale.status == "confirmed")
    if args.get("entity_id", "").isdigit():
        query = query.filter(Sale.entity_id == int(args["entity_id"]))
    q = (args.get("q") or "").strip()
    if q:
        query = query.join(Entity, Entity.id == Sale.entity_id).filter(
            db.or_(Sale.number.ilike(f"%{q}%"), Entity.name.ilike(f"%{q}%"), Sale.purchase_order.ilike(f"%{q}%")))
    rows = query.order_by(Sale.status != "draft", Sale.issue_date.desc(), Sale.id.desc()).limit(500).all()
    if status in ("confirmed", "partially_delivered", "delivered"):
        rows = [o for o in rows if customer_orders.display_status(o) == status]
    elif status == "open":
        rows = [o for o in rows if customer_orders.display_status(o) != "delivered"]
    return jsonify(items=[order_row(o) for o in rows], meta={
        "statuses": [{"value": "open", "label": "À livrer"}, *({"value": k, "label": v} for k, v in ORDER_STATUS_LABELS.items())],
        "clients": [{"value": str(e.id), "label": e.name} for e in
                    Entity.query.join(Sale, Sale.entity_id == Entity.id).filter(Sale.kind == "order")
                    .distinct().order_by(Entity.name)]})


@bp.route(f"{PREFIX}/to-deliver")
def customer_orders_to_deliver():
    """Commandes à livrer (toutes, ou d'un client : `entity_id`) et commandé non livré par produit et semaine."""
    _require_module()
    entity_id = request.args.get("entity_id", "")
    orders = customer_orders.open_for(int(entity_id)) if entity_id.isdigit() else customer_orders.to_deliver()
    return jsonify(items=[order_row(o) for o in orders], backlog=[
        {"label": r["label"], "unit": r["unit"], "total": sale_documents._qty(r["total"]),
         "weeks": {w: sale_documents._qty(q) for w, q in r["weeks"].items()}}
        for r in customer_orders.backlog(orders)])


# ------------------------------------------------------------------ brouillon, modification

@bp.route(PREFIX, methods=["POST"])
def customer_orders_create():
    with _errors():
        order = customer_orders.create(json_body())
    return jsonify(item=order_detail(order), notices=[notice("Brouillon de commande enregistré.")]), 201


@bp.route(f"{PREFIX}/<int:order_id>")
def customer_orders_detail(order_id):
    return jsonify(item=order_detail(_order(order_id)))


@bp.route(f"{PREFIX}/<int:order_id>", methods=["PATCH"])
def customer_orders_update(order_id):
    order = _order(order_id)
    with _errors():
        customer_orders.update(order, json_body())
    return jsonify(item=order_detail(order), notices=[notice("Commande enregistrée.")])


@bp.route(f"{PREFIX}/<int:order_id>", methods=["DELETE"])
def customer_orders_delete(order_id):
    order = _order(order_id)
    with _errors():
        customer_orders.delete(order)
    return jsonify(notices=[notice("Brouillon de commande supprimé.")])


@bp.route(f"{PREFIX}/<int:order_id>/copy", methods=["POST"])
def customer_orders_copy(order_id):
    order = _order(order_id)
    with _errors():
        new = customer_orders.copy(order)
    return jsonify(item=order_detail(new), notices=[notice("Copie enregistrée en brouillon.")]), 201


@bp.route("/sales/<int:sale_id>/to-order", methods=["POST"])
def sales_to_order(sale_id):
    quote = get_or_404(Sale, sale_id, "Pièce introuvable.")
    with _errors():
        order = customer_orders.from_quote(quote)
    return jsonify(item=order_detail(order), notices=[notice("Commande créée en brouillon : vérifiez-la puis confirmez-la.")]), 201


# ------------------------------------------------------------------ confirmation, solde, annulation, livraison

@bp.route(f"{PREFIX}/<int:order_id>/confirm", methods=["POST"])
def customer_orders_confirm(order_id):
    order = _order(order_id)
    with _errors():
        customer_orders.confirm(order)
    return jsonify(item=order_detail(order), notices=[notice(f"Commande {order.number} confirmée.")])


@bp.route(f"{PREFIX}/<int:order_id>/close", methods=["POST"])
def customer_orders_close(order_id):
    order = _order(order_id)
    with _errors():
        customer_orders.close(order, json_body().get("reason"))
    return jsonify(item=order_detail(order), notices=[notice(f"Commande {order.number} soldée.")])


@bp.route(f"{PREFIX}/<int:order_id>/cancel", methods=["POST"])
def customer_orders_cancel(order_id):
    order = _order(order_id)
    with _errors():
        customer_orders.cancel(order, json_body().get("reason"))
    return jsonify(item=order_detail(order), notices=[notice(f"Commande {order.number} annulée.")])


@bp.route(f"{PREFIX}/<int:order_id>/prepare-delivery", methods=["POST"])
def customer_orders_prepare_delivery(order_id):
    order = _order(order_id)
    with _errors():
        note = customer_orders.prepare_delivery(order, user_id=current_user.id if current_user.is_authenticated else None)
    return jsonify(item={"id": note.id}, notices=[notice(
        "Bon de livraison préparé avec le reste à livrer : ajustez les quantités puis validez-le.")]), 201


# ------------------------------------------------------------------ commandes permanentes (lot L3)

@bp.route(f"{PREFIX}/due")
def customer_orders_due():
    """Prépare les échéances arrivées (commandes permanentes : une semaine avant la livraison), puis liste les
    commandes préparées à confirmer."""
    from app.services import recurrence
    _require_module()
    prepared = recurrence.prepare_due()
    return jsonify(items=[order_row(o) for o in recurrence.due_orders()], meta={"prepared": prepared})


@bp.route(f"{PREFIX}/confirm-batch", methods=["POST"])
def customer_orders_confirm_batch():
    """`{ids}` : confirme les brouillons choisis (un échec n'arrête pas les autres)."""
    _require_module()
    ids = [int(i) for i in json_body().get("ids") or [] if str(i).isdigit()]
    confirmed, errors = 0, []
    for order in Sale.query.filter(Sale.id.in_(ids or [0]), Sale.kind == "order", Sale.status == "draft").order_by(Sale.id):
        try:
            customer_orders.confirm(order)
            confirmed += 1
        except SaleError as exc:
            errors.append(f"{order.entity.name} : {exc.message}")
    return jsonify(notices=[notice(f"{confirmed} commande(s) confirmée(s).", "success" if confirmed else "info"),
                            *[notice(e, "warning") for e in errors]])
