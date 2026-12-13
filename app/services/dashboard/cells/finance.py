"""Cellules du lot TB3 (design_tableau_de_bord_parametrable.md § 4.2) : solde bancaire, TVA due, stocks, aides PAC,
emprunts, marges par activité. Chaque fonction reprend le service de l'écran de détail, pour afficher la même valeur.

Un réglage qui ne désigne plus rien dans la base de la structure (compte supprimé, identifiant d'une autre
structure) rend la cellule indisponible : `None`, la cellule est masquée (design § 3.2 et § 9).
"""
from __future__ import annotations

from datetime import date

from app.extensions import db


def _get(model, value):
    """Objet désigné par un réglage (`None` si absent ou introuvable dans cette base)."""
    try:
        return db.session.get(model, int(value))
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ banque

def bank_balance(ctx, fy, settings) -> dict | None:
    """Solde d'un compte (ou de tous, caisses comprises) à la fin de l'exercice, au plus aujourd'hui, comme l'écran
    Comptes et caisses : solde comptable (`cash.ledger_balance`) et, pour les comptes bancaires qui ont des relevés,
    solde des relevés (`bank_balance.bank_balance`)."""
    from app.models import BankAccount
    from app.services import bank_balance as service
    from app.services.cash import ledger_balance

    wanted = settings.get("bank_account_id")
    if wanted is not None:
        ba = _get(BankAccount, wanted)
        if ba is None:
            return None
        accounts = [ba]
    else:
        accounts = db.session.query(BankAccount).order_by(BankAccount.label).all()
        if not accounts:
            return None
    at = service.balance_date(fy)
    with_statements = [ba for ba in accounts if ba.kind == "bank" and ba.transactions.count()]
    statements = [service.bank_balance(ba, fy) for ba in with_statements]
    return {"cents": sum(ledger_balance(ba.account_id, at) for ba in accounts), "at": at.isoformat(),
            "bank_cents": sum(b["balance_cents"] for b in statements) if statements else None,
            "label": accounts[0].label if wanted is not None else None, "count": len(accounts)}


# ------------------------------------------------------------------ TVA

def vat_due(ctx, fy, settings) -> dict | None:
    """Position de TVA envers l'État à la date des soldes (fin de l'exercice, au plus aujourd'hui) : TVA collectée
    (4457) moins déductible et crédit à reporter (4456), plus TVA déclarée à décaisser (4455). Positive : à payer ;
    négative : crédit de TVA. `declared` : part déjà liquidée par une déclaration (4455 et 44567) ; `pending` : TVA
    de la période en cours, pas encore déclarée. Rien sans mouvement (structure non assujettie)."""
    from app.models import Account
    from app.services import bank_balance as service
    from app.services.cash import ledger_balance

    at = service.balance_date(fy)
    accounts = (db.session.query(Account)
                .filter(Account.code.like("4455%") | Account.code.like("4456%") | Account.code.like("4457%")).all())
    balances = {a.code: ledger_balance(a.id, at) for a in accounts}
    if not any(balances.values()):
        return None
    declared = -sum(v for code, v in balances.items() if code.startswith(("4455", "44567")))
    total = -sum(balances.values())
    return {"cents": total, "declared_cents": declared, "pending_cents": total - declared, "at": at.isoformat()}


# ------------------------------------------------------------------ stocks

def stock(ctx, fy, settings) -> dict | None:
    """Dernier inventaire saisi (exercice affiché ou le plus récent avant lui) : valeur comptable et fiscale, comme
    l'écran Inventaire de clôture (`stock_tax.totals`)."""
    from app.models import FiscalYear, StockLine
    from app.services import stock_tax

    with_lines = (db.session.query(FiscalYear).join(StockLine, StockLine.fiscal_year_id == FiscalYear.id)
                  .filter(FiscalYear.start_date <= fy.start_date)
                  .order_by(FiscalYear.start_date.desc()).first())
    if with_lines is None:
        return None
    totals = stock_tax.totals(with_lines)
    return {"cents": totals["accounting_cents"], "fiscal_cents": totals["fiscal_cents"],
            "at": with_lines.end_date.isoformat(), "fiscal_year": with_lines.label}


# ------------------------------------------------------------------ aides PAC

def pac_aids(ctx, fy, settings) -> dict | None:
    """Aides d'une campagne (par défaut celle que l'écran Aides ouvre) : acquis, reçu, reste à recevoir
    (`aids.totals`)."""
    from app.services import aids

    try:
        campaign = int(settings["campaign"]) if settings.get("campaign") is not None else aids.default_campaign()
    except (TypeError, ValueError):
        return None
    rows = aids.listing(campaign)
    if not rows:
        return None
    totals = aids.totals(rows)
    return {"campaign": campaign, "count": len(rows), "acquired_cents": totals["acquired_cents"],
            "paid_cents": totals["paid_cents"], "remaining_cents": totals["remaining_cents"]}


# ------------------------------------------------------------------ emprunts

def loans(ctx, fy, settings, today: date | None = None) -> dict | None:
    """Capital restant dû aujourd'hui et prochaine échéance, d'un emprunt ou de tous (`loans.payload`)."""
    from app.models import Loan
    from app.services import loans as service

    today = today or date.today()
    wanted = settings.get("loan_id")
    if wanted is not None:
        loan = _get(Loan, wanted)
        if loan is None:
            return None
        rows = [loan]
    else:
        rows = db.session.query(Loan).order_by(Loan.label).all()
        if not rows:
            return None
    items = [service.payload(loan, today=today) for loan in rows]
    upcoming = sorted((i["next_due"] | {"label": i["label"]} for i in items if i["next_due"]), key=lambda d: d["date"])
    return {"remaining_cents": sum(i["remaining_cents"] for i in items), "count": len(items),
            "label": items[0]["label"] if wanted is not None else None,
            "next_due": upcoming[0] if upcoming else None}


# ------------------------------------------------------------------ marges par activité

def chart_margins(ctx, fy, settings) -> dict | None:
    """Produit, marge brute et résultat par activité de l'exercice, comme l'écran Marges par activité
    (`analytic_margins.view`) ; filtré sur une activité ou une campagne."""
    from app.services import analytic_margins

    try:
        campaign = int(settings["campaign"]) if settings.get("campaign") is not None else None
        activity = int(settings["activity_id"]) if settings.get("activity_id") is not None else None
    except (TypeError, ValueError):
        return None
    data = analytic_margins.view(fy, campaign)
    rows = [r for r in data["productions"] if activity is None or r["activity_id"] == activity]
    if not rows:
        return None
    return {"campaign": campaign, "rows": [
        {"label": f"{r['activity']} {r['campaign_year']}", "produit": r["production_cents"] / 100,
         "marge": r["gross_margin_cents"] / 100, "resultat": r["result_after_cents"] / 100} for r in rows]}
