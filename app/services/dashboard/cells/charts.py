"""Cellules graphiques : séries mensuelles (app/queries/dashboard.py), une série par cellule.

Réglage `period` (lot TB3) : `fy` (exercice choisi en haut de la page, par défaut) ou `rolling12` (12 derniers mois,
quel que soit l'exercice) ; `chart_bank` peut se limiter à un compte (`bank_account_id`)."""
from __future__ import annotations

from app.queries import dashboard as q


def _period(fy, settings):
    return q.rolling12() if settings.get("period") == "rolling12" else fy


def chart_result(ctx, fy, settings) -> dict:
    labels, produits, charges, nets = q.monthly_result(_period(fy, settings))
    return {"monthly": [{"month": m, "produits": p, "charges": c, "net": n}
                        for m, p, c, n in zip(labels, produits, charges, nets)]}


def chart_sales(ctx, fy, settings) -> dict:
    labels, sales, pos, invoices = q.monthly_sales(_period(fy, settings))
    return {"odoo": "odoo" in ctx.integrations,
            "monthly": [{"month": m, "ventes": v, "pos": p, "factures": f}
                        for m, v, p, f in zip(labels, sales, pos, invoices)]}


def chart_bank(ctx, fy, settings) -> dict | None:
    from app.extensions import db
    from app.models import BankAccount

    wanted = settings.get("bank_account_id")
    label = None
    if wanted is not None:
        ba = db.session.get(BankAccount, int(wanted)) if str(wanted).isdigit() else None
        if ba is None:
            return None                                  # compte supprimé : cellule indisponible
        label = ba.label
    labels, balances = q.bank_balance_evolution(_period(fy, settings), ba.id if wanted is not None else None)
    return {"label": label, "monthly": [{"month": m, "solde": b} for m, b in zip(labels, balances)]}
