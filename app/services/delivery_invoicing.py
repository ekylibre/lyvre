"""Facturation des livraisons (lot L1, claudedocs/design_livraisons.md § 3.3).

1 à n bons **livrés**, non facturés, d'un **même client** et d'un **même mois civil** (facture
récapitulative, CGI art. 289-I-2) → une facture brouillon ordinaire (`Sale kind = invoice`), relue
puis émise comme les autres (numéro `F-`, écriture VE, Qonto, PDP : inchangés).

- Prix d'une ligne : celui du bon, sinon celui de la ligne de commande (lot L2), sinon celui du
  catalogue ; absent → ligne à 0, signalée, et l'émission est bloquée (`issue_problems`).
- Regroupement (D7) : `lines` (une ligne de facture par ligne de bon), `grouped` (par produit, libellé,
  unité, prix), `auto` (regroupé au-delà de 3 bons).
- Le lien est posé dès le brouillon (`delivery_notes.invoice_id`, C4) : supprimer le brouillon libère
  les bons ; un avoir ne les libère pas (D8)."""
from __future__ import annotations

import json
from collections import OrderedDict, defaultdict
from datetime import date, timedelta

from app.extensions import db
from app.models import DeliveryNote, DeliveryNoteLine, Entity, Sale, SaleLine
from app.services.delivery_notes import DeliveryError, address_of, same_address
from app.services.sale_entry import compute, default_sale_account, vat_mode_for

GROUP_MODES = ("auto", "lines", "grouped")
AUTO_GROUP_ABOVE = 3


def resolve_price(line: DeliveryNoteLine) -> int | None:
    if line.unit_price_cents is not None:
        return line.unit_price_cents
    if line.order_line is not None and line.order_line.unit_price_cents:  # lot L2 : prix de la commande
        return line.order_line.unit_price_cents
    if line.product is not None and line.product.sale_price_cents is not None:
        return line.product.sale_price_cents
    return None


def estimated_cents(note: DeliveryNote) -> int:
    """Montant HT estimé d'un bon (prix connus seulement)."""
    total = 0
    for line in note.lines:
        price = resolve_price(line)
        if price is not None:
            total += round(line.quantity_milli * price / 1000)
    return total


def missing_prices(note: DeliveryNote) -> int:
    return sum(1 for line in note.lines if resolve_price(line) is None)


def _month(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


def _month_end(day: date) -> date:
    first_next = date(day.year + (day.month == 12), day.month % 12 + 1, 1)
    return first_next - timedelta(days=1)


class SplitRequired(DeliveryError):
    """Bons de plusieurs mois civils : une facture par mois (`split` : [{month, ids}])."""

    def __init__(self, split):
        super().__init__("Ces bons couvrent plusieurs mois : une facture récapitulative ne porte que sur un mois "
                         "civil. Facturez-les mois par mois.", status=409)
        self.split = split


def _load(note_ids) -> list[DeliveryNote]:
    ids = sorted({int(i) for i in note_ids or [] if str(i).isdigit()})
    if not ids:
        raise DeliveryError("Choisissez au moins un bon livré.", "ids")
    notes = DeliveryNote.query.filter(DeliveryNote.id.in_(ids)).order_by(DeliveryNote.delivered_on,
                                                                         DeliveryNote.id).all()
    if len(notes) != len(ids):
        raise DeliveryError("Bon introuvable.", status=404)
    return notes


def check(notes: list[DeliveryNote]) -> None:
    for note in notes:
        if note.status != "delivered":
            raise DeliveryError(f"Le bon {note.number or note.id} n'est pas livré (validez-le d'abord).", status=409)
        if note.invoice_id is not None:
            raise DeliveryError(f"Le bon {note.number} est déjà repris sur une facture.", status=409)
    if len({n.entity_id for n in notes}) > 1:
        raise DeliveryError("Les bons d'une facture doivent être du même client.", status=409)
    months = OrderedDict()
    for note in notes:
        months.setdefault(_month(note.delivered_on), []).append(note.id)
    if len(months) > 1:
        raise SplitRequired([{"month": m, "ids": ids} for m, ids in months.items()])


def _grouped(mode: str, notes) -> bool:
    if mode not in GROUP_MODES:
        raise DeliveryError("Regroupement inconnu.", "group")
    return mode == "grouped" or (mode == "auto" and len(notes) > AUTO_GROUP_ABOVE)


def goods_account():
    """Compte de vente d'une ligne libre (marchandise livrée) : 701…, puis 707…, sinon le compte par défaut."""
    from app.models import Account
    for prefix in ("701", "707"):
        account = (Account.query.filter(Account.code.like(f"{prefix}%"), Account.is_header.is_(False))
                   .order_by(Account.code).first())
        if account is not None:
            return account
    return default_sale_account()


def _sale_line(position, source: DeliveryNoteLine, price, fallback, description=None) -> SaleLine:
    product = source.product
    account = product.sale_account if product is not None and product.sale_account_id else fallback
    return SaleLine(position=position, product_id=source.product_id, label=source.label, description=description,
                    quantity_milli=source.quantity_milli, unit=source.unit, unit_price_cents=price or 0,
                    discount_bp=0, vat_rate_bp=(product.vat_rate_bp or 0) if product is not None else 0,
                    account_id=account.id if account else None,
                    nature=product.nature if product is not None else "goods")


def build(notes: list[DeliveryNote], group: str = "auto") -> tuple[Sale, list[str], list]:
    """Facture brouillon (non enregistrée), avertissements et liens (ligne de bon, ligne de facture) à poser."""
    from app.services import billing

    check(notes)
    entity: Entity = notes[0].entity
    grouped = _grouped(group, notes)
    fallback = goods_account()
    warnings = []
    today = date.today()
    last = max(n.delivered_on for n in notes)
    first = min(n.delivered_on for n in notes)
    if today > _month_end(last):
        warnings.append(f"Facture récapitulative émise après la fin du mois des livraisons ({_month_end(last):%d/%m/%Y}).")

    lines: list[SaleLine] = []
    links: list[tuple[DeliveryNoteLine, SaleLine]] = []
    if grouped:
        by_key: dict[tuple, SaleLine] = {}
        for note in notes:
            for source in note.lines:
                price = resolve_price(source)
                key = (source.product_id, source.label, source.unit or "", price)
                target = by_key.get(key)
                if target is None:
                    target = _sale_line(len(lines), source, price, fallback)
                    by_key[key] = target
                    lines.append(target)
                else:
                    target.quantity_milli += source.quantity_milli
                links.append((source, target))
    else:
        for note in notes:
            for source in note.lines:
                mention = f"{note.number} du {note.delivered_on:%d/%m/%Y}"
                description = f"{source.description} — {mention}" if source.description else mention
                target = _sale_line(len(lines), source, resolve_price(source), fallback, description)
                lines.append(target)
                links.append((source, target))
    unpriced = sorted({s.label for s, _ in links if resolve_price(s) is None})
    if unpriced:
        warnings.append(f"Prix manquant (ni sur le bon, ni au catalogue) : {', '.join(unpriced)}. "
                        "Saisissez-le sur la facture avant de l'émettre.")
    if any(s.product is None for s, _ in links) and vat_mode_for(today) != "none":
        warnings.append("Lignes sans produit du catalogue : vérifiez leur taux de TVA et leur compte de vente.")

    natures = {l.nature for l in lines}
    references = list(OrderedDict.fromkeys(n.customer_reference for n in notes if n.customer_reference))
    settings = billing.get()
    sale = Sale(kind="invoice", status="draft", source="app", entity=entity, issue_date=today,
                due_date=today + timedelta(days=settings.payment_terms_days or 0),
                operation_type="goods" if natures == {"goods"} else "services" if natures == {"services"} else "both",
                service_start=first if first != last else None, service_end=last if first != last else None,
                purchase_order=", ".join(references)[:100] or None)
    orders = {n.order_id for n in notes}
    if len(orders) == 1 and None not in orders:
        sale.order_id = orders.pop()  # lot L2 : commande d'origine (information)
    sale.vat_mode = vat_mode_for(today)
    sale.vat_regime = getattr(entity, "vat_regime", None) or "fr"
    addresses = {json.dumps(n.address, sort_keys=True) for n in notes}
    if len(addresses) == 1:
        delivery = json.loads(addresses.pop())
        main = {"address_line1": entity.address_line1, "address_line2": entity.address_line2,
                "postal_code": entity.postal_code, "city": entity.city}
        if not same_address(delivery, main):
            sale.delivery_address = json.dumps(delivery, ensure_ascii=False)
    sale.lines = lines
    compute(sale)
    return sale, warnings, links


def invoice(note_ids, group: str = "auto") -> tuple[Sale, list[str]]:
    notes = _load(note_ids)
    sale, warnings, links = build(notes, group)
    db.session.add(sale)
    db.session.flush()
    for note in notes:
        note.invoice_id = sale.id
    for source, target in links:
        source.invoice_line_id = target.id
    db.session.commit()
    return sale, warnings


def bill_month(year: int, month: int, group: str = "auto") -> dict:
    """Une facture brouillon par client pour ses bons livrés non facturés du mois (L5)."""
    try:
        start = date(int(year), int(month), 1)
    except (TypeError, ValueError):
        raise DeliveryError("Mois invalide.", "month") from None
    end = _month_end(start)
    by_client = defaultdict(list)
    for note in (DeliveryNote.query.filter(DeliveryNote.status == "delivered", DeliveryNote.invoice_id.is_(None),
                                           DeliveryNote.delivered_on.between(start, end))
                 .order_by(DeliveryNote.delivered_on, DeliveryNote.id)):
        by_client[note.entity_id].append(note.id)
    created, warnings = [], []
    for ids in by_client.values():
        sale, notes_warnings = invoice(ids, group)
        created.append(sale)
        warnings += [f"{sale.entity.name} : {w}" for w in notes_warnings]
    return {"invoices": created, "warnings": warnings}


# ------------------------------------------------------------------ à facturer

def to_invoice() -> list[dict]:
    """Bons livrés non facturés, groupés par client, du plus ancien au plus récent."""
    notes = (DeliveryNote.query.filter(DeliveryNote.status == "delivered", DeliveryNote.invoice_id.is_(None))
             .order_by(DeliveryNote.delivered_on, DeliveryNote.id).all())
    groups: dict[int, dict] = OrderedDict()
    today = date.today()
    for note in notes:
        group = groups.setdefault(note.entity_id, {"entity": note.entity, "notes": [], "estimated_cents": 0,
                                                   "missing_prices": 0, "oldest": note.delivered_on})
        group["notes"].append(note)
        group["estimated_cents"] += estimated_cents(note)
        group["missing_prices"] += missing_prices(note)
    out = list(groups.values())
    for group in out:
        group["age_days"] = (today - group["oldest"]).days
    out.sort(key=lambda g: g["oldest"])
    return out


def stale_summary(days: int = 30) -> dict:
    """Bons livrés non facturés depuis plus de `days` jours (tableau de bord, L6)."""
    limit = date.today() - timedelta(days=days)
    notes = DeliveryNote.query.filter(DeliveryNote.status == "delivered", DeliveryNote.invoice_id.is_(None),
                                      DeliveryNote.delivered_on < limit).all()
    return {"count": len(notes), "estimated_cents": sum(estimated_cents(n) for n in notes)}


# ------------------------------------------------------------------ facture ↔ bons

def notes_of(sale: Sale) -> list[DeliveryNote]:
    if sale.id is None or sale.kind != "invoice":
        return []
    return DeliveryNote.query.filter_by(invoice_id=sale.id).order_by(DeliveryNote.delivered_on, DeliveryNote.id).all()


def release(sale: Sale, note: DeliveryNote) -> Sale:
    """Retire un bon d'une facture brouillon : ses quantités sont retirées des lignes qui les portent
    (ligne supprimée à zéro), le bon redevient « à facturer »."""
    if sale.status != "draft":
        raise DeliveryError("Facture émise : passez un avoir (le bon reste facturé).", status=409)
    if note.invoice_id != sale.id:
        raise DeliveryError("Ce bon n'est pas repris sur cette facture.", status=409)
    by_id = {l.id: l for l in sale.lines}
    for source in note.lines:
        target = by_id.get(source.invoice_line_id)
        if target is not None:
            target.quantity_milli -= source.quantity_milli
            if target.quantity_milli <= 0:
                sale.lines.remove(target)
        source.invoice_line_id = None
    note.invoice_id = None
    for position, line in enumerate(sale.lines):
        line.position = position
    compute(sale)
    db.session.commit()
    return sale


def on_invoice_deleted(sale: Sale) -> None:
    """Brouillon de facture supprimé : ses bons redeviennent « à facturer » (sans commit)."""
    for note in DeliveryNote.query.filter_by(invoice_id=sale.id):
        note.invoice_id = None
        for line in note.lines:
            line.invoice_line_id = None


def on_lines_replaced(sale: Sale) -> None:
    """Lignes du brouillon réécrites par le formulaire : les liens de ligne tombent, les bons restent liés."""
    ids = [l.id for l in sale.lines if l.id is not None]
    if ids:
        (DeliveryNoteLine.query.filter(DeliveryNoteLine.invoice_line_id.in_(ids))
         .update({"invoice_line_id": None}, synchronize_session=False))


def issue_problems(sale: Sale) -> list[str]:
    """Facture issue de bons : une ligne sans prix bloque l'émission."""
    if sale.kind != "invoice" or sale.id is None or not DeliveryNote.query.filter_by(invoice_id=sale.id).count():
        return []
    unpriced = [str(i) for i, line in enumerate(sale.lines, start=1) if not line.unit_price_cents]
    return [f"Prix manquant (ligne {', '.join(unpriced)}) : facture issue de bons de livraison."] if unpriced else []
