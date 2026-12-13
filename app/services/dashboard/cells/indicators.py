"""Cellules d'indicateurs de l'exercice : mêmes calculs que l'ancien `GET /dashboard` (app/queries/dashboard.py et
sale_settlement.receivables_summary)."""
from __future__ import annotations

from app.queries import dashboard as q


def result(ctx, fy, settings) -> dict:
    return {"cents": q.resultat_courant_cents(fy)}


def odoo_sales(ctx, fy, settings) -> dict:
    return {"cents": q.total_sales_cents(fy)}


def stancer_payouts(ctx, fy, settings) -> dict:
    return {"cents": q.total_payouts_cents(fy)}


def members(ctx, fy, settings) -> dict:
    return {"count": q.new_members_count(fy)}


def _sales(fy) -> dict | None:
    from app.services import sale_settlement

    summary = sale_settlement.receivables_summary(fy.start_date, fy.end_date)
    return summary if summary["has_sales"] else None


def invoiced(ctx, fy, settings) -> dict | None:
    s = _sales(fy)
    return {"cents": s["revenue_cents"]} if s else None


def receivables(ctx, fy, settings) -> dict | None:
    s = _sales(fy)
    return {"cents": s["receivable_cents"]} if s else None


def overdue(ctx, fy, settings) -> dict | None:
    s = _sales(fy)
    return {"count": s["overdue_count"], "cents": s["overdue_cents"]} if s else None


def budget(ctx, fy, settings) -> dict:
    """Le suivi du budget est lu par l'écran (`/budgets/tracking`) : la cellule ne transmet que l'exercice."""
    return {"fiscal_year_id": fy.id}


def agenda_week(ctx, fy, settings) -> dict:
    """L'échéancier de la semaine est lu par l'écran (`/agenda/summary`), indépendamment de l'exercice."""
    return {}
