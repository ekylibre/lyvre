"""Bons de livraison (lot L1, claudedocs/design_livraisons.md § 3.1).

Brouillon modifiable et supprimable ; « Valider » attribue le numéro `BL-AAAA-NNNN` (compteur des
ventes, sans trou), fige l'adresse et produit le PDF ; un bon livré non facturé s'annule (motif) et
se corrige par annulation + copie (D6). Aucun effet comptable : seule la facture est comptabilisée.

Quantité × 1000, prix HT unitaire en centimes **facultatif** (repris du catalogue à la facturation)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from flask import render_template

from app.extensions import db
from app.models import DeliveryNote, DeliveryNoteLine, Entity, Product
from app.models.delivery import MODES
from app.services.sale_entry import SaleError, _round, parse_date, parse_decimal

DeliveryError = SaleError


# ------------------------------------------------------------------ adresse

def address_of(entity: Entity | None) -> dict:
    """Adresse de livraison du client : la sienne si renseignée, sinon l'adresse principale."""
    if entity is None:
        return {}
    if entity.delivery_line1 or entity.delivery_city:
        return {"name": entity.name, "address_line1": entity.delivery_line1, "address_line2": entity.delivery_line2,
                "postal_code": entity.delivery_postal_code, "city": entity.delivery_city}
    return {"name": entity.name, "address_line1": entity.address_line1, "address_line2": entity.address_line2,
            "postal_code": entity.postal_code, "city": entity.city}


def same_address(a: dict, b: dict) -> bool:
    keys = ("address_line1", "address_line2", "postal_code", "city")
    return all((a.get(k) or "").strip().lower() == (b.get(k) or "").strip().lower() for k in keys)


# ------------------------------------------------------------------ saisie

@dataclass
class Header:
    entity: Entity
    delivered_on: date
    mode: str
    carrier_name: str | None
    customer_reference: str | None
    note: str | None
    show_prices: bool


def _entity(data) -> Entity:
    from app.services.sale_entry import _client
    return _client(data)


def parse_header(data: dict) -> Header:
    mode = data.get("mode") or "own"
    if mode not in MODES:
        raise DeliveryError("Mode de livraison inconnu.", "mode")

    def text(key, size=None):
        value = str(data.get(key) or "").strip()
        return (value[:size] if size else value) or None

    carrier = text("carrier_name", 200) if mode == "carrier" else None
    return Header(entity=_entity(data),
                  delivered_on=parse_date(data.get("delivered_on"), "Date de livraison", "delivered_on") or date.today(),
                  mode=mode, carrier_name=carrier, customer_reference=text("customer_reference", 100),
                  note=text("note"), show_prices=bool(data.get("show_prices")))


def _order_line(row, allowed: set[int]) -> int | None:
    """Lien vers la ligne de commande (bon préparé depuis une commande, lot L2) : gardé s'il appartient à la commande."""
    value = row.get("order_line_id")
    return int(value) if str(value or "").isdigit() and int(value) in allowed else None


def parse_lines(rows, order_line_ids: set[int] | None = None) -> list[DeliveryNoteLine]:
    if not isinstance(rows, list):
        raise DeliveryError("Lignes attendues.", "lines")
    lines = []
    for index, row in enumerate(rows, start=1):
        label = str(row.get("label") or "").strip()[:300]
        product = None
        if row.get("product_id"):
            product = db.session.get(Product, int(row["product_id"])) if str(row["product_id"]).isdigit() else None
        if not label and product is not None:
            label = product.name[:300]
        quantity = parse_decimal(row.get("quantity"), f"Quantité de la ligne {index}", "lines", Decimal(0))
        if not label and quantity is None:
            continue  # ligne vide
        if not label:
            raise DeliveryError(f"Désignation de la ligne {index} manquante.", "lines")
        if quantity is None or quantity <= 0:
            raise DeliveryError(f"Quantité de la ligne {index} manquante.", "lines")
        price = parse_decimal(row.get("unit_price"), f"Prix de la ligne {index}", "lines", Decimal(0))
        lines.append(DeliveryNoteLine(
            position=len(lines), product_id=product.id if product else None, label=label,
            description=str(row.get("description") or "").strip() or None,
            quantity_milli=_round(quantity * 1000),
            unit=str(row.get("unit") or "").strip()[:20] or (product.unit if product else None),
            unit_price_cents=None if price is None else _round(price * 100),
            order_line_id=_order_line(row, order_line_ids or set())))
    return lines


def _apply(note: DeliveryNote, header: Header, lines: list[DeliveryNoteLine]) -> None:
    note.entity = header.entity
    note.delivered_on = header.delivered_on
    note.mode, note.carrier_name = header.mode, header.carrier_name
    note.customer_reference, note.note, note.show_prices = header.customer_reference, header.note, header.show_prices
    note.lines = lines


def _require_draft(note: DeliveryNote) -> None:
    if note.status != "draft":
        raise DeliveryError("Bon livré : il ne se modifie plus (annulez-le puis corrigez une copie).", status=409)


def create(data: dict, user_id=None) -> DeliveryNote:
    note = DeliveryNote(status="draft", source="app", created_by_id=user_id)
    _apply(note, parse_header(data), parse_lines(data.get("lines")))
    db.session.add(note)
    db.session.commit()
    return note


def update(note: DeliveryNote, data: dict) -> DeliveryNote:
    _require_draft(note)
    allowed = {l.id for l in note.order.lines} if note.order is not None else set()
    header, lines = parse_header(data), parse_lines(data.get("lines"), allowed)
    if note.order is not None and header.entity.id != note.entity_id:
        raise DeliveryError("Bon d'une commande : le client ne change pas.", "entity_id")
    note.lines.clear()
    db.session.flush()
    _apply(note, header, lines)
    db.session.commit()
    return note


def delete(note: DeliveryNote) -> None:
    if note.status != "draft":
        raise DeliveryError("Bon livré : il ne se supprime pas (annulez-le).", status=409)
    db.session.delete(note)
    db.session.commit()


def _copy_lines(note: DeliveryNote, keep_order=False) -> list[DeliveryNoteLine]:
    return [DeliveryNoteLine(position=i, product_id=l.product_id, label=l.label, description=l.description,
                             quantity_milli=l.quantity_milli, unit=l.unit, unit_price_cents=l.unit_price_cents,
                             order_line_id=l.order_line_id if keep_order else None)
            for i, l in enumerate(note.lines)]


def copy(note: DeliveryNote, user_id=None, commit=True) -> DeliveryNote:
    """Nouveau brouillon daté d'aujourd'hui : même client, mêmes lignes, sans lien de commande."""
    new = DeliveryNote(status="draft", source="app", entity=note.entity, delivered_on=date.today(), mode=note.mode,
                       carrier_name=note.carrier_name, customer_reference=note.customer_reference,
                       show_prices=note.show_prices, created_by_id=user_id, lines=_copy_lines(note))
    db.session.add(new)
    if commit:
        db.session.commit()
    return new


def last_for(entity_id: int) -> DeliveryNote | None:
    """Dernier bon du client (livré de préférence), pour « Reprendre le dernier bon »."""
    base = DeliveryNote.query.filter(DeliveryNote.entity_id == entity_id, DeliveryNote.status != "canceled")
    return (base.filter(DeliveryNote.status == "delivered").order_by(DeliveryNote.delivered_on.desc(),
                                                                       DeliveryNote.id.desc()).first()
            or base.order_by(DeliveryNote.id.desc()).first())


# ------------------------------------------------------------------ validation, annulation

def deliver_problems(note: DeliveryNote) -> list[str]:
    if note.status != "draft":
        return ["Bon déjà validé."]
    problems = []
    if not note.lines:
        problems.append("Ajoutez au moins une ligne.")
    if note.delivered_on > date.today():
        problems.append("Date de livraison dans le futur : validez le bon le jour de la livraison.")
    return problems


def deliver(note: DeliveryNote) -> DeliveryNote:
    """Numéro `BL-` (sous verrou, annulé avec la transaction), adresse figée, PDF : un seul commit."""
    from app.services.sale_issue import next_number

    problems = deliver_problems(note)
    if problems:
        db.session.rollback()
        raise DeliveryError(" ".join(problems), status=409)
    try:
        note.number, note.series_seq = next_number("delivery_note", note.delivered_on.year)
        note.series_year = note.delivered_on.year
        note.status = "delivered"
        note.delivered_at = datetime.utcnow()
        note.delivery_address = json.dumps(address_of(note.entity), ensure_ascii=False)
        store_pdf(note)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return note


def cancel(note: DeliveryNote, reason: str | None, commit=True) -> DeliveryNote:
    if note.status == "draft":
        raise DeliveryError("Bon en brouillon : supprimez-le.", status=409)
    if note.status == "canceled":
        raise DeliveryError("Bon déjà annulé.", status=409)
    if note.invoice_id is not None:
        raise DeliveryError("Bon repris sur une facture : retirez-le de la facture brouillon, ou passez un avoir.",
                            status=409)
    reason = (reason or "").strip()
    if not reason:
        raise DeliveryError("Motif d'annulation obligatoire.", "reason")
    note.status, note.canceled_reason = "canceled", reason[:1000]
    if commit:
        db.session.commit()
    return note


def correct(note: DeliveryNote, reason: str | None = None, user_id=None) -> DeliveryNote:
    """Annulation + copie (D6) : le bon livré reste numéroté et annulé, la copie est un brouillon."""
    cancel(note, reason or "Corrigé par un nouveau bon", commit=False)
    new = copy(note, user_id, commit=False)
    new.delivered_on = note.delivered_on
    new.copied_from_id = note.id
    if note.order_id is not None and note.order is not None and note.order.status == "confirmed":
        new.order_id = note.order_id  # la correction livre toujours la commande (lot L2)
        new.lines = _copy_lines(note, keep_order=True)
    db.session.commit()
    return new


# ------------------------------------------------------------------ état affiché

STATUS_LABELS = {"draft": "Brouillon", "delivered": "Livré", "invoicing": "En facturation", "invoiced": "Facturé",
                 "canceled": "Annulé"}


def display_status(note: DeliveryNote) -> str:
    """État lu (C5) : un bon livré lié à une facture brouillon est « en facturation », à une facture émise
    « facturé »."""
    if note.status == "delivered" and note.invoice is not None:
        return "invoicing" if note.invoice.status == "draft" else "invoiced"
    return note.status


# ------------------------------------------------------------------ PDF

def _date(value) -> str:
    return value.strftime("%d/%m/%Y") if value else ""


def render_html(note: DeliveryNote) -> str:
    from app.services import billing, organization
    from app.services.delivery_invoicing import resolve_price
    from app.services.sale_documents import _qty
    from app.utils.money import euros

    settings, org = billing.get(), organization.get()
    logo = billing.logo_file(settings)
    prices = {l.id: resolve_price(l) for l in note.lines} if note.show_prices else {}
    return render_template(
        "deliveries/note.html", note=note, org=org, settings=settings, address=note.address,
        client=note.entity, rcs_mention=organization.rcs_mention(org), mode=MODES.get(note.mode, ""),
        logo_src=logo.as_uri() if logo else None, money=euros, date=_date, qty=_qty, prices=prices,
        footer_line=f"Bon de livraison {note.number or 'brouillon'} — {org.name}")


def render_pdf(note: DeliveryNote) -> bytes:
    from weasyprint import HTML
    return HTML(string=render_html(note)).write_pdf()


def store_pdf(note: DeliveryNote) -> None:
    from app.services.attachments import instance_dir
    folder = instance_dir() / "livraisons" / str(note.delivered_on.year)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{note.number}.pdf"
    path.write_bytes(render_pdf(note))
    note.pdf_path = str(path.relative_to(instance_dir()))


def pdf_file(note: DeliveryNote) -> Path | None:
    from app.services.attachments import instance_dir
    if not note.pdf_path:
        return None
    path = (instance_dir() / note.pdf_path).resolve()
    return path if path.is_relative_to(instance_dir().resolve()) and path.is_file() else None


def filename(note: DeliveryNote) -> str:
    return f"bon-de-livraison-{note.number or f'brouillon-{note.id}'}.pdf"


# ------------------------------------------------------------------ envoi par email (lot L4)

DEFAULT_SUBJECT = "Bon de livraison {numero} — {organisation}"
DEFAULT_BODY = ("Bonjour,\n\nVeuillez trouver ci-joint le bon de livraison {numero} du {date}.\n\n"
                "Cordialement,\n{organisation}")


def recipients_of(note: DeliveryNote) -> list[str]:
    from app.models import Sale
    from app.services.sale_issue import recipients_of as sale_recipients
    return sale_recipients(Sale(entity=note.entity))


def message_for(note: DeliveryNote) -> tuple[str, str]:
    from app.services import organization
    values = {"numero": note.number or "", "date": f"{note.delivered_on:%d/%m/%Y}", "organisation": organization.get().name,
              "client": note.entity.name}
    subject, body = DEFAULT_SUBJECT, DEFAULT_BODY
    for key, value in values.items():
        subject, body = subject.replace("{" + key + "}", value), body.replace("{" + key + "}", value)
    return subject, body


def send(note: DeliveryNote, to=None, cc=None, subject=None, body=None) -> None:
    """Envoie le PDF d'un bon validé (SMTP de l'intégration), journal dans `sale_emails`."""
    from app.models import SaleEmail
    from app.services.membership_reminders import _build_message, _open_smtp, smtp_settings
    from app.services.sale_issue import _html

    if note.status != "delivered" or not note.number:
        raise DeliveryError("Seul un bon validé s'envoie.", status=409)
    recipients = list(to) if to else recipients_of(note)
    path = pdf_file(note)
    if not recipients:
        raise DeliveryError("Aucune adresse email (fiche du client).", "to")
    if path is None:
        raise DeliveryError("PDF du bon introuvable.", status=409)
    settings = smtp_settings()
    default_subject, default_body = message_for(note)
    text_subject = (subject or default_subject)[:255]
    message = _build_message(settings["sender"], ", ".join(recipients), text_subject, _html(body or default_body))
    if cc:
        message["Cc"] = ", ".join(cc)
    message.add_attachment(path.read_bytes(), maintype="application", subtype="pdf", filename=filename(note))
    log = SaleEmail(delivery_note_id=note.id, purpose="send", channel="smtp", subject=text_subject,
                    recipients=", ".join(recipients + list(cc or [])))
    try:
        server = _open_smtp(settings)
        try:
            server.send_message(message)
        finally:
            try:
                server.quit()
            except Exception:  # noqa: BLE001 — fermeture best-effort
                pass
        log.status = "sent"
    except Exception as exc:  # noqa: BLE001 — échec journalisé, puis signalé
        log.status, log.error = "failed", str(exc)[:500]
    db.session.add(log)
    db.session.commit()
    if log.status == "failed":
        raise DeliveryError(f"Envoi impossible : {log.error}", status=502)
