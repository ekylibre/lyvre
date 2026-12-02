"""Livraisons clients, lot L1 (claudedocs/design_livraisons.md § 8) : bons de livraison (saisie, copie,
validation `BL-`, PDF, annulation, correction), écran « À facturer », facturation de 1 à n bons d'un même
client et d'un même mois, « Facturer le mois », retrait d'un bon d'une facture brouillon.

Module activable par instance (`Instance.has_deliveries`, C11) : désactivé, ces routes répondent 404."""
from contextlib import contextmanager
from datetime import date
from io import BytesIO

from flask import g, jsonify, request, send_file
from flask_login import current_user

from app.extensions import db
from app.models import DeliveryNote, Entity, Sale
from app.models.delivery import MODES
from app.services import catalog, delivery_invoicing, delivery_notes
from app.services.delivery_invoicing import SplitRequired
from app.services.delivery_notes import STATUS_LABELS, DeliveryError
from app.services.sale_documents import _qty
from app.utils.list_filters import apply_month_filter, month_options_for_fy, parse_month

from . import ApiError, bp, get_or_404, invalid, json_body, notice

UNIT_OPTIONS = ["unité", "kg", "t", "l", "hl", "colis", "caisse", "palette", "botte", "douzaine"]


def _require_module():
    inst = getattr(g, "current_instance", None)
    if inst is None or not inst.has_deliveries:
        raise ApiError("not_found", "Module Livraisons désactivé (Configuration › Structure).", status=404)


@contextmanager
def _errors():
    _require_module()
    try:
        yield
    except SplitRequired as exc:
        db.session.rollback()
        raise ApiError("split_required", exc.message, status=409, extra={"split": exc.split}) from None
    except DeliveryError as exc:
        db.session.rollback()
        if exc.status == 422:
            raise invalid(exc.message, exc.field) from None
        code = {409: "conflict", 502: "send_failed"}.get(exc.status, "not_found")
        raise ApiError(code, exc.message, status=exc.status) from None


def _iso(value):
    return value.isoformat() if value else None


def _money(cents):
    return "" if cents is None else f"{cents / 100:.2f}".replace(".", ",")


def _user_id():
    return current_user.id if current_user and current_user.is_authenticated else None


def _invoice_ref(note: DeliveryNote):
    inv = note.invoice
    return {"id": inv.id, "number": inv.number, "status": inv.status} if inv is not None else None


def note_row(n: DeliveryNote) -> dict:
    status = delivery_notes.display_status(n)
    return {"id": n.id, "number": n.number, "status": status, "status_label": STATUS_LABELS[status],
            "delivered_on": _iso(n.delivered_on), "client": {"id": n.entity_id, "name": n.entity.name},
            "lines_count": len(n.lines), "estimated_cents": delivery_invoicing.estimated_cents(n),
            "missing_prices": delivery_invoicing.missing_prices(n), "customer_reference": n.customer_reference or "",
            "invoice": _invoice_ref(n), "source": n.source,
            "order": {"id": n.order_id, "number": n.order.number} if n.order is not None else None}


def note_detail(n: DeliveryNote) -> dict:
    return {**note_row(n), "mode": n.mode, "mode_label": MODES.get(n.mode, ""), "carrier_name": n.carrier_name or "",
            "note": n.note or "", "show_prices": n.show_prices, "address": n.address,
            "canceled_reason": n.canceled_reason, "copied_from_id": n.copied_from_id,
            "lines": [{"id": l.id, "product_id": str(l.product_id or ""), "label": l.label,
                       "order_line_id": str(l.order_line_id or ""),
                       "description": l.description or "", "quantity": _qty(l.quantity_milli), "unit": l.unit or "",
                       "unit_price": _money(l.unit_price_cents),
                       "catalog_price": _money(l.product.sale_price_cents) if l.product is not None else ""}
                      for l in n.lines],
            "deliver_problems": delivery_notes.deliver_problems(n) if n.status == "draft" else [],
            "recipients": delivery_notes.recipients_of(n),
            "emails": [{"sent_at": _iso(e.sent_at), "recipients": e.recipients, "status": e.status, "error": e.error}
                       for e in n.emails],
            "pdf_url": f"/api/v1/delivery-notes/{n.id}/pdf"}


# ------------------------------------------------------------------ liste, formulaire

@bp.route("/delivery-notes")
def delivery_notes_list():
    _require_module()
    args = request.args
    query = DeliveryNote.query
    status = args.get("status")
    if status in ("draft", "canceled"):
        query = query.filter(DeliveryNote.status == status)
    elif status == "delivered" or args.get("to_invoice") == "1":
        query = query.filter(DeliveryNote.status == "delivered", DeliveryNote.invoice_id.is_(None))
    elif status in ("invoicing", "invoiced"):
        wanted = "draft" if status == "invoicing" else None
        query = query.join(Sale, Sale.id == DeliveryNote.invoice_id).filter(
            Sale.status == wanted if wanted else Sale.status != "draft")
    if args.get("entity_id", "").isdigit():
        query = query.filter(DeliveryNote.entity_id == int(args["entity_id"]))
    q = (args.get("q") or "").strip()
    if q:
        query = query.join(Entity, Entity.id == DeliveryNote.entity_id).filter(
            db.or_(DeliveryNote.number.ilike(f"%{q}%"), Entity.name.ilike(f"%{q}%"),
                   DeliveryNote.customer_reference.ilike(f"%{q}%")))
    query = apply_month_filter(query, DeliveryNote.delivered_on, parse_month(args.get("month")))
    rows = query.order_by(DeliveryNote.status != "draft", DeliveryNote.delivered_on.desc(),
                          DeliveryNote.id.desc()).limit(500).all()
    return jsonify(items=[note_row(n) for n in rows], meta={
        "statuses": [{"value": k, "label": v} for k, v in STATUS_LABELS.items()],
        "clients": [{"value": str(e.id), "label": e.name} for e in
                    Entity.query.join(DeliveryNote, DeliveryNote.entity_id == Entity.id).distinct().order_by(Entity.name)],
        "months": month_options_for_fy(), "drafts": sum(1 for n in rows if n.status == "draft"),
        "stale": delivery_invoicing.stale_summary()})


@bp.route("/delivery-notes/form-options")
def delivery_notes_form_options():
    _require_module()
    return jsonify(
        clients=[{"value": str(e.id), "label": e.name, "address": delivery_notes.address_of(e)}
                 for e in Entity.query.order_by(Entity.name)],
        products=[{"value": str(p.id), "label": p.name, "unit": p.unit or "",
                   "price": _money(p.sale_price_cents), "description": p.description or ""}
                  for p in catalog.sale_products()],
        units=UNIT_OPTIONS, modes=[{"value": k, "label": v} for k, v in MODES.items()], today=date.today().isoformat())


@bp.route("/delivery-notes/last")
def delivery_notes_last():
    _require_module()
    entity_id = request.args.get("entity_id", "")
    note = delivery_notes.last_for(int(entity_id)) if entity_id.isdigit() else None
    return jsonify(item=note_detail(note) if note is not None else None)


# ------------------------------------------------------------------ brouillons

@bp.route("/delivery-notes", methods=["POST"])
def delivery_notes_create():
    with _errors():
        note = delivery_notes.create(json_body(), user_id=_user_id())
    return jsonify(item=note_detail(note), notices=[notice("Brouillon de bon de livraison enregistré.")]), 201


@bp.route("/delivery-notes/<int:note_id>")
def delivery_notes_detail(note_id):
    _require_module()
    return jsonify(item=note_detail(get_or_404(DeliveryNote, note_id, "Bon introuvable.")))


@bp.route("/delivery-notes/<int:note_id>", methods=["PATCH"])
def delivery_notes_update(note_id):
    note = get_or_404(DeliveryNote, note_id, "Bon introuvable.")
    with _errors():
        delivery_notes.update(note, json_body())
    return jsonify(item=note_detail(note), notices=[notice("Brouillon enregistré.")])


@bp.route("/delivery-notes/<int:note_id>", methods=["DELETE"])
def delivery_notes_delete(note_id):
    note = get_or_404(DeliveryNote, note_id, "Bon introuvable.")
    with _errors():
        delivery_notes.delete(note)
    return jsonify(notices=[notice("Brouillon supprimé.")])


# ------------------------------------------------------------------ validation, annulation, copie

@bp.route("/delivery-notes/<int:note_id>/deliver", methods=["POST"])
def delivery_notes_deliver(note_id):
    note = get_or_404(DeliveryNote, note_id, "Bon introuvable.")
    with _errors():
        delivery_notes.deliver(note)
    return jsonify(item=note_detail(note), notices=[notice(f"Bon {note.number} validé.")])


@bp.route("/delivery-notes/<int:note_id>/cancel", methods=["POST"])
def delivery_notes_cancel(note_id):
    note = get_or_404(DeliveryNote, note_id, "Bon introuvable.")
    with _errors():
        delivery_notes.cancel(note, json_body().get("reason"))
    return jsonify(item=note_detail(note), notices=[notice(f"Bon {note.number} annulé.")])


@bp.route("/delivery-notes/<int:note_id>/correct", methods=["POST"])
def delivery_notes_correct(note_id):
    note = get_or_404(DeliveryNote, note_id, "Bon introuvable.")
    with _errors():
        new = delivery_notes.correct(note, json_body().get("reason"), user_id=_user_id())
    return jsonify(item=note_detail(new), notices=[notice(
        f"Bon {note.number} annulé ; corrigez la copie puis validez-la.")]), 201


@bp.route("/delivery-notes/<int:note_id>/copy", methods=["POST"])
def delivery_notes_copy(note_id):
    note = get_or_404(DeliveryNote, note_id, "Bon introuvable.")
    with _errors():
        new = delivery_notes.copy(note, user_id=_user_id())
    return jsonify(item=note_detail(new), notices=[notice("Copie enregistrée en brouillon.")]), 201


@bp.route("/delivery-notes/<int:note_id>/pdf")
def delivery_notes_pdf(note_id):
    _require_module()
    note = get_or_404(DeliveryNote, note_id, "Bon introuvable.")
    download = request.args.get("download") == "1"
    path = delivery_notes.pdf_file(note)
    if path is not None and note.status == "delivered":
        return send_file(path, mimetype="application/pdf", as_attachment=download,
                         download_name=delivery_notes.filename(note))
    # Brouillon (aperçu) ou bon annulé (mention « ANNULÉ ») : rendu à la demande.
    return send_file(BytesIO(delivery_notes.render_pdf(note)), mimetype="application/pdf", as_attachment=download,
                     download_name=delivery_notes.filename(note))


@bp.route("/delivery-notes/<int:note_id>/send", methods=["POST"])
def delivery_notes_send(note_id):
    """`{to, cc?, subject?, body?}` : PDF du bon par email (lot L4, SMTP de l'intégration)."""
    from app.services import sale_issue
    from . import require_integration
    note = get_or_404(DeliveryNote, note_id, "Bon introuvable.")
    _require_module()
    require_integration("smtp")
    data = json_body()
    with _errors():
        to = sale_issue.validate_emails(data.get("to"), "to")
        cc = sale_issue.validate_emails(data.get("cc"), "cc")
        delivery_notes.send(note, to=to or None, cc=cc, subject=(data.get("subject") or "").strip() or None,
                            body=(data.get("body") or "").strip() or None)
    return jsonify(item=note_detail(note), notices=[notice(f"Bon {note.number} envoyé.")])


# ------------------------------------------------------------------ à facturer, facturation

@bp.route("/delivery-notes/to-invoice")
def delivery_notes_to_invoice():
    _require_module()
    groups = delivery_invoicing.to_invoice()
    return jsonify(items=[{"client": {"id": g_["entity"].id, "name": g_["entity"].name},
                           "estimated_cents": g_["estimated_cents"], "missing_prices": g_["missing_prices"],
                           "oldest": _iso(g_["oldest"]), "age_days": g_["age_days"],
                           "notes": [note_row(n) for n in g_["notes"]]} for g_ in groups],
                   meta={"group_modes": [{"value": "auto", "label": "Automatique (regroupé au-delà de 3 bons)"},
                                         {"value": "lines", "label": "Une ligne par ligne de bon"},
                                         {"value": "grouped", "label": "Regroupé par produit et prix"}],
                         "stale": delivery_invoicing.stale_summary()})


@bp.route("/delivery-notes/invoice", methods=["POST"])
def delivery_notes_invoice():
    data = json_body()
    with _errors():
        sale, warnings = delivery_invoicing.invoice(data.get("ids"), data.get("group") or "auto")
    return jsonify(item={"id": sale.id, "total_cents": sale.total_cents}, notices=[
        notice("Brouillon de facture créé : vérifiez-le puis émettez-le."),
        *[notice(w, "warning") for w in warnings]]), 201


@bp.route("/delivery-notes/bill-month", methods=["POST"])
def delivery_notes_bill_month():
    data = json_body()
    month = parse_month(data.get("month"))
    if month is None:
        raise invalid("Mois invalide.", "month")
    with _errors():
        result = delivery_invoicing.bill_month(month[0], month[1], data.get("group") or "auto")
    count = len(result["invoices"])
    return jsonify(items=[{"id": s.id, "client": s.entity.name, "total_cents": s.total_cents}
                          for s in result["invoices"]],
                   notices=[notice(f"{count} brouillon(s) de facture créé(s)." if count
                                   else "Aucun bon à facturer sur ce mois.", "success" if count else "info"),
                            *[notice(w, "warning") for w in result["warnings"]]])


@bp.route("/sales/<int:sale_id>/release-note", methods=["POST"])
def sales_release_note(sale_id):
    sale = get_or_404(Sale, sale_id, "Pièce introuvable.")
    note_id = json_body().get("note_id")
    note = get_or_404(DeliveryNote, int(note_id) if str(note_id).isdigit() else 0, "Bon introuvable.")
    with _errors():
        delivery_invoicing.release(sale, note)
    return jsonify(notices=[notice(f"Bon {note.number} retiré de la facture : il est de nouveau à facturer.")])


# ------------------------------------------------------------------ clôture : factures à établir (lot L4)

def _fiscal_year(fy_id):
    from app.models import FiscalYear
    _require_module()
    return get_or_404(FiscalYear, fy_id, "Exercice introuvable.")


@bp.route("/fiscal-years/<int:fy_id>/delivery-accrual")
def delivery_accrual(fy_id):
    from app.services import delivery_closing
    return jsonify(item=delivery_closing.accrual(_fiscal_year(fy_id)))


@bp.route("/fiscal-years/<int:fy_id>/delivery-accrual", methods=["POST"])
def delivery_accrual_post(fy_id):
    from app.services import delivery_closing
    fy = _fiscal_year(fy_id)
    with _errors():
        entry = delivery_closing.post_accrual(fy, _user_id())
    return jsonify(item=delivery_closing.accrual(fy), notices=[notice(f"Factures à établir passées ({entry.reference}).")]), 201


@bp.route("/fiscal-years/<int:fy_id>/delivery-accrual", methods=["DELETE"])
def delivery_accrual_delete(fy_id):
    from app.services import delivery_closing
    fy = _fiscal_year(fy_id)
    with _errors():
        delivery_closing.delete_accrual(fy, _user_id())
    return jsonify(item=delivery_closing.accrual(fy), notices=[notice("Écriture de factures à établir supprimée.")])
