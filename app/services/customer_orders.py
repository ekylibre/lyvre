"""Commandes clients (lot L2, claudedocs/design_livraisons.md § 3.2).

Une commande est une vente `kind = order` (C1) : mêmes lignes, client, totaux, PDF et envoi que les
devis et factures. Statuts stockés : brouillon, confirmée (numéro `C-AAAA-NNNN`, accusé de commande en
PDF), soldée (reliquat abandonné, motif), annulée (rien de livré). « Livrée en partie » et « Livrée »
se calculent : quantité livrée d'une ligne = somme des lignes de bons **livrés** qui lui sont liées
(C6) ; annuler un bon remet donc ses quantités « à livrer » sans rien recalculer.

La commande ne se facture pas : on facture les bons (ce qui est livré). « Préparer la livraison »
crée un bon brouillon avec le reste à livrer de chaque ligne (livraisons partielles possibles)."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func

from app.extensions import db
from app.models import DeliveryNote, DeliveryNoteLine, Sale, SaleLine
from app.models.sale import ORDER_STATUS_LABELS
from app.services import sale_entry
from app.services.sale_entry import SaleError


# ------------------------------------------------------------------ quantités livrées

def delivered_by_line(order: Sale) -> dict[int, int]:
    """Quantité livrée (× 1000) par ligne de commande : lignes de bons livrés liées."""
    ids = [l.id for l in order.lines]
    if not ids:
        return {}
    rows = (db.session.query(DeliveryNoteLine.order_line_id, func.sum(DeliveryNoteLine.quantity_milli))
            .join(DeliveryNote, DeliveryNote.id == DeliveryNoteLine.note_id)
            .filter(DeliveryNoteLine.order_line_id.in_(ids), DeliveryNote.status == "delivered")
            .group_by(DeliveryNoteLine.order_line_id).all())
    return {line_id: int(qty or 0) for line_id, qty in rows}


def remaining_by_line(order: Sale) -> dict[int, int]:
    delivered = delivered_by_line(order)
    return {l.id: max(l.quantity_milli - delivered.get(l.id, 0), 0) for l in order.lines}


def display_status(order: Sale) -> str:
    if order.status != "confirmed":
        return order.status
    delivered = delivered_by_line(order)
    if not any(delivered.values()):
        return "confirmed"
    if all(delivered.get(l.id, 0) >= l.quantity_milli for l in order.lines):
        return "delivered"
    return "partially_delivered"


def status_label(order: Sale) -> str:
    return ORDER_STATUS_LABELS.get(display_status(order), order.status)


def notes_of(order: Sale) -> list[DeliveryNote]:
    return (DeliveryNote.query.filter(DeliveryNote.order_id == order.id)
            .order_by(DeliveryNote.delivered_on, DeliveryNote.id).all())


def _has_deliveries(order: Sale) -> bool:
    return DeliveryNote.query.filter(DeliveryNote.order_id == order.id, DeliveryNote.status == "delivered").count() > 0


def _require_order(sale: Sale) -> None:
    if sale.kind != "order":
        raise SaleError("Ce n'est pas une commande client.", status=409)


# ------------------------------------------------------------------ saisie

def create(data: dict) -> Sale:
    return sale_entry.create(data, kind="order")


def update(order: Sale, data: dict) -> Sale:
    """Brouillon : modification libre. Confirmée : tant que rien n'est livré (PDF régénéré) ; les bons
    brouillons préparés perdent leur lien de ligne (à refaire)."""
    from app.services import billing
    _require_order(order)
    if order.status == "draft":
        return sale_entry.update(order, data)
    if order.status != "confirmed":
        raise SaleError("Commande soldée ou annulée : elle ne se modifie plus.", status=409)
    if _has_deliveries(order):
        raise SaleError("Commande déjà livrée en partie : elle ne se modifie plus (soldez-la et faites-en une nouvelle).",
                        status=409)
    header, lines = sale_entry.parse_header(data), sale_entry.parse_lines(data.get("lines"))
    if header.entity.id != order.entity_id:
        raise SaleError("Le client d'une commande confirmée ne change pas.", "entity_id")
    header.issue_date = order.issue_date  # date de commande (et numéro) inchangées
    ids = [l.id for l in order.lines]
    if ids:
        (DeliveryNoteLine.query.filter(DeliveryNoteLine.order_line_id.in_(ids))
         .update({"order_line_id": None}, synchronize_session=False))
    order.lines.clear()
    db.session.flush()
    sale_entry._apply(order, header, lines, billing.get())
    _store_pdf(order)
    db.session.commit()
    return order


def copy(order: Sale) -> Sale:
    """Nouvelle commande brouillon du même client, mêmes lignes, datée d'aujourd'hui."""
    _require_order(order)
    new = Sale(kind="order", status="draft", source="app", entity=order.entity, issue_date=date.today(),
               operation_type=order.operation_type, purchase_order=None, terms=order.terms, header=order.header,
               footer=order.footer, vat_regime=order.vat_regime)
    new.vat_mode = sale_entry.vat_mode_for(new.issue_date)
    new.lines = [_line_copy(l, i) for i, l in enumerate(order.lines)]
    sale_entry.compute(new)
    db.session.add(new)
    db.session.commit()
    return new


def _line_copy(l: SaleLine, position: int, quantity_milli: int | None = None) -> SaleLine:
    return SaleLine(position=position, product_id=l.product_id, label=l.label, description=l.description,
                    quantity_milli=l.quantity_milli if quantity_milli is None else quantity_milli, unit=l.unit,
                    unit_price_cents=l.unit_price_cents, discount_bp=l.discount_bp, vat_rate_bp=l.vat_rate_bp,
                    account_id=l.account_id, project_id=l.project_id, nature=l.nature)


def from_quote(quote: Sale) -> Sale:
    """Devis émis ou accepté → commande brouillon (lignes, client, textes) ; le devis passe « Commandé »."""
    if quote.kind != "quote" or quote.status not in ("issued", "accepted"):
        raise SaleError("Seul un devis émis ou accepté se transforme en commande.", status=409)
    order = Sale(kind="order", status="draft", source="app", entity=quote.entity, quote_id=quote.id,
                 issue_date=date.today(), operation_type=quote.operation_type,
                 purchase_order=quote.purchase_order or (f"Devis {quote.number}" if quote.number else None),
                 terms=quote.terms, header=quote.header, footer=quote.footer, vat_regime=quote.vat_regime)
    order.vat_mode = sale_entry.vat_mode_for(order.issue_date)
    order.lines = [_line_copy(l, i) for i, l in enumerate(quote.lines)]
    sale_entry.compute(order)
    quote.status = "ordered"
    db.session.add(order)
    db.session.commit()
    return order


def delete(order: Sale) -> None:
    _require_order(order)
    if order.status != "draft":
        raise SaleError("Commande confirmée : annulez-la ou soldez-la.", status=409)
    quote = db.session.get(Sale, order.quote_id) if order.quote_id else None
    db.session.delete(order)
    db.session.flush()
    if quote is not None and quote.status == "ordered" and not Sale.query.filter_by(kind="order", quote_id=quote.id).count():
        quote.status = "accepted"  # brouillon de commande abandonné : le devis redevient accepté
    db.session.commit()


# ------------------------------------------------------------------ confirmation, solde, annulation

def confirm_problems(order: Sale) -> list[str]:
    if order.status != "draft":
        return ["Commande déjà confirmée."]
    problems = []
    if not order.lines:
        problems.append("Ajoutez au moins une ligne.")
    if order.requested_date and order.requested_date < order.issue_date:
        problems.append("Date de livraison souhaitée antérieure à la commande.")
    return problems


def _store_pdf(order: Sale) -> None:
    from app.services import sale_documents
    sale_documents.store_pdf(order)


def confirm(order: Sale) -> Sale:
    """Numéro `C-` sous verrou (sans trou), adresse de livraison figée, accusé de commande en PDF : un seul commit."""
    from app.services.delivery_notes import address_of, same_address
    from app.services.sale_issue import next_number

    _require_order(order)
    problems = confirm_problems(order)
    if problems:
        db.session.rollback()
        raise SaleError(" ".join(problems), status=409)
    try:
        order.issue_date = order.issue_date or date.today()
        order.number, order.series_seq = next_number("order", order.issue_date.year)
        order.series_year = order.issue_date.year
        order.status = "confirmed"
        order.client_snapshot = sale_entry.json_snapshot(order.entity)
        delivery = address_of(order.entity)
        main = {"address_line1": order.entity.address_line1, "address_line2": order.entity.address_line2,
                "postal_code": order.entity.postal_code, "city": order.entity.city}
        order.delivery_address = json.dumps(delivery, ensure_ascii=False) if not same_address(delivery, main) else None
        _store_pdf(order)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return order


def close(order: Sale, reason: str | None) -> Sale:
    """Solde : on renonce au reliquat (motif). Une commande entièrement livrée se solde aussi (archivage)."""
    _require_order(order)
    if order.status != "confirmed":
        raise SaleError("Seule une commande confirmée se solde.", status=409)
    reason = (reason or "").strip()
    if not reason and display_status(order) != "delivered":
        raise SaleError("Motif obligatoire pour abandonner le reste à livrer.", "reason")
    order.status, order.closed_reason = "closed", reason[:1000] or None
    db.session.commit()
    return order


def cancel(order: Sale, reason: str | None) -> Sale:
    _require_order(order)
    if order.status != "confirmed":
        raise SaleError("Seule une commande confirmée s'annule (un brouillon se supprime).", status=409)
    if _has_deliveries(order):
        raise SaleError("Commande déjà livrée en partie : soldez-la au lieu de l'annuler.", status=409)
    reason = (reason or "").strip()
    if not reason:
        raise SaleError("Motif d'annulation obligatoire.", "reason")
    for note in DeliveryNote.query.filter_by(order_id=order.id, status="draft"):
        note.order_id = None
        for line in note.lines:
            line.order_line_id = None
    order.status, order.closed_reason = "canceled", reason[:1000]
    db.session.commit()
    return order


# ------------------------------------------------------------------ livraison

def prepare_delivery(order: Sale, user_id=None) -> DeliveryNote:
    """Bon brouillon avec le reste à livrer de chaque ligne (prix, lien de ligne, référence du client)."""
    _require_order(order)
    if order.status != "confirmed":
        raise SaleError("Confirmez la commande avant de préparer sa livraison.", status=409)
    remaining = remaining_by_line(order)
    lines = [DeliveryNoteLine(position=i, product_id=l.product_id, label=l.label, description=l.description,
                              quantity_milli=remaining[l.id], unit=l.unit, unit_price_cents=l.unit_price_cents,
                              order_line_id=l.id)
             for i, l in enumerate(ol for ol in order.lines if remaining.get(ol.id, 0) > 0)]
    if not lines:
        raise SaleError("Tout est déjà livré : soldez la commande.", status=409)
    note = DeliveryNote(status="draft", source="app", entity=order.entity, order_id=order.id, delivered_on=date.today(),
                        mode="own", customer_reference=order.purchase_order or order.number, created_by_id=user_id,
                        lines=lines)
    db.session.add(note)
    db.session.commit()
    return note


def open_for(entity_id: int) -> list[Sale]:
    """Commandes confirmées d'un client avec un reste à livrer (nouveau bon : « livrer une commande »)."""
    orders = (Sale.query.filter(Sale.kind == "order", Sale.status == "confirmed", Sale.entity_id == entity_id)
              .order_by(Sale.requested_date.nullslast(), Sale.id).all())
    return [o for o in orders if display_status(o) != "delivered"]


def to_deliver() -> list[Sale]:
    """Commandes confirmées non entièrement livrées, par date souhaitée (sans date : à la fin)."""
    orders = (Sale.query.filter(Sale.kind == "order", Sale.status == "confirmed")
              .order_by(Sale.requested_date.nullslast(), Sale.issue_date, Sale.id).all())
    return [o for o in orders if display_status(o) != "delivered"]


def is_late(order: Sale, today: date | None = None) -> bool:
    return bool(order.requested_date and order.requested_date < (today or date.today())
                and display_status(order) in ("confirmed", "partially_delivered"))


def backlog(orders: list[Sale] | None = None) -> list[dict]:
    """Commandé non livré par produit (libellé, unité) et semaine de livraison souhaitée (D13)."""
    orders = to_deliver() if orders is None else orders
    table: dict[tuple, dict] = {}
    for order in orders:
        remaining = remaining_by_line(order)
        day = order.requested_date or order.issue_date
        week = day - timedelta(days=day.weekday())
        for line in order.lines:
            qty = remaining.get(line.id, 0)
            if qty <= 0:
                continue
            key = (line.product_id or line.label, line.unit or "")
            row = table.setdefault(key, {"label": line.label, "unit": line.unit or "", "weeks": defaultdict(int), "total": 0})
            row["weeks"][week.isoformat()] += qty
            row["total"] += qty
    rows = sorted(table.values(), key=lambda r: r["label"].lower())
    for row in rows:
        row["weeks"] = dict(sorted(row["weeks"].items()))
    return rows
