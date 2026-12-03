"""Livraisons à la clôture (lot L4, claudedocs/design_livraisons.md § 3.4, D3).

Bons **livrés** au plus tard le dernier jour de l'exercice et non facturés à cette date (sans facture, facture
brouillon, ou facture émise après la clôture) : produit de l'exercice à constater en **factures à établir**.
Écriture d'inventaire **proposée** puis passée par l'utilisateur : D 4181 (TTC) / C 70x (HT par compte de vente)
/ C 44587 (TVA, exercice assujetti), datée du dernier jour, extournée à l'ouverture de N+1 (`closing`).
Montants estimés comme à la facturation (prix du bon, de la commande, du catalogue) : un bon sans prix est signalé,
compté à zéro."""
from __future__ import annotations

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from app.extensions import db
from app.models import Account, DeliveryNote, JournalEntry, Sale
from app.models.journal_entry import SOURCE_INVENTORY
from app.services.sale_entry import SaleError

ACCRUAL_REF = "delivery_accrual"
RECEIVABLE = ("4181", "Clients — factures à établir")
VAT = ("44587", "TVA sur factures à établir")


def _round(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def pending_notes(fy) -> list[DeliveryNote]:
    """Bons livrés dans l'exercice (ou avant) et non facturés au dernier jour."""
    notes = (DeliveryNote.query.outerjoin(Sale, Sale.id == DeliveryNote.invoice_id)
             .filter(DeliveryNote.status == "delivered", DeliveryNote.delivered_on <= fy.end_date,
                     db.or_(DeliveryNote.invoice_id.is_(None), Sale.status == "draft", Sale.issue_date > fy.end_date))
             .order_by(DeliveryNote.delivered_on, DeliveryNote.id).all())
    return notes


def accrual_entry(fy) -> JournalEntry | None:
    return JournalEntry.query.filter_by(fiscal_year_id=fy.id, source=SOURCE_INVENTORY, source_ref=ACCRUAL_REF).first()


def accrual(fy) -> dict:
    """Proposition : bons, HT par compte de vente, TVA par taux (exercice assujetti), écriture déjà passée."""
    from app.services.delivery_invoicing import goods_account, resolve_price

    fallback = goods_account()
    by_account: dict[str, int] = defaultdict(int)
    by_rate: dict[int, int] = defaultdict(int)
    rows, unpriced = [], 0
    for note in pending_notes(fy):
        note_cents = 0
        for line in note.lines:
            price = resolve_price(line)
            if price is None:
                unpriced += 1
                continue
            cents = _round(Decimal(line.quantity_milli) * price / 1000)
            product = line.product
            account = (product.sale_account if product is not None and product.sale_account_id else fallback)
            by_account[account.code if account else "?"] += cents
            rate = (line.order_line.vat_rate_bp if line.order_line is not None
                    else (product.vat_rate_bp or 0) if product is not None else 0)
            by_rate[rate or 0] += cents
            note_cents += cents
        rows.append({"id": note.id, "number": note.number, "delivered_on": note.delivered_on.isoformat(),
                     "client": note.entity.name, "untaxed_cents": note_cents,
                     "invoice": {"id": note.invoice.id, "number": note.invoice.number} if note.invoice else None})
    vat = sum(_round(Decimal(base) * rate / 10000) for rate, base in by_rate.items()) if fy.vat_liable else 0
    untaxed = sum(by_account.values())
    entry = accrual_entry(fy)
    return {"notes": rows, "unpriced_lines": unpriced, "untaxed_cents": untaxed, "vat_cents": vat,
            "total_cents": untaxed + vat,
            "accounts": [{"code": code, "untaxed_cents": cents} for code, cents in sorted(by_account.items())],
            "entry": ({"id": entry.id, "reference": entry.reference,
                       "amount_cents": sum(l.debit_cents for l in entry.lines)} if entry is not None else None)}


def _ensure_account(code: str, label: str, parent_prefix: str) -> None:
    if Account.query.filter_by(code=code).first() is not None:
        return
    parent = (Account.query.filter(Account.code == parent_prefix).first()
              or Account.query.filter(Account.code == parent_prefix[:3]).first())
    db.session.add(Account(code=code, label=label, account_type="TIERS", parent_id=parent.id if parent else None))
    db.session.flush()


def post_accrual(fy, user_id=None) -> JournalEntry:
    from app.services import closing
    data = accrual(fy)
    if data["entry"] is not None:
        raise SaleError("Factures à établir déjà passées : supprimez l'écriture pour la recalculer.", status=409)
    if data["total_cents"] <= 0:
        raise SaleError("Aucun bon livré non facturé à chiffrer à la clôture.", status=409)
    if any(a["code"] == "?" for a in data["accounts"]):
        raise SaleError("Compte de vente introuvable pour certaines lignes (plan comptable sans compte 70…).", status=409)
    _ensure_account(*RECEIVABLE, "418")
    lines = [{"account_code": RECEIVABLE[0], "debit_cents": data["total_cents"], "credit_cents": 0}]
    lines += [{"account_code": a["code"], "debit_cents": 0, "credit_cents": a["untaxed_cents"]} for a in data["accounts"]]
    if data["vat_cents"]:
        _ensure_account(*VAT, "4458")
        lines.append({"account_code": VAT[0], "debit_cents": 0, "credit_cents": data["vat_cents"]})
    try:
        return closing.add_inventory_lines(fy, "accrued_income", lines,
                                           f"Livraisons non facturées à la clôture ({len(data['notes'])} bon(s))",
                                           user_id=user_id, source_ref=ACCRUAL_REF)
    except closing.ClosingError as exc:
        db.session.rollback()
        raise SaleError(exc.message, status=exc.status) from None


def delete_accrual(fy, user_id=None) -> None:
    from app.services import closing
    entry = accrual_entry(fy)
    if entry is None:
        raise SaleError("Aucune écriture de factures à établir.", status=404)
    try:
        closing.delete_inventory(fy, entry.id, user_id)
    except closing.ClosingError as exc:
        raise SaleError(exc.message, status=exc.status) from None


def checks(fy) -> list[tuple[str, str, int, str]]:
    """Contrôle de clôture : bons livrés non facturés sans écriture de factures à établir."""
    if DeliveryNote.query.first() is None:
        return []
    notes = pending_notes(fy)
    if notes and accrual_entry(fy) is None:
        return [("delivery_accrual", "Bons livrés non facturés à la clôture sans factures à établir (4181) : passez "
                 "l'écriture proposée à l'inventaire", len(notes), "anomaly")]
    return []
