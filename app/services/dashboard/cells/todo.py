"""Cellules « À traiter » (`todo`) et « Livraisons à faire » (`deliveries_todo`).

`todo` reprend la carte « À traiter » du lot DB1 : le serveur applique désormais les filtres que l'écran faisait
(saisies par clé d'API et brouillard ancien pour qui écrit, brouillard en partie double seulement). La trésorerie
négative prévue et les intégrations recommandées restent lues par l'écran (prévisionnel, session).
"""
from __future__ import annotations


def stale_deliveries() -> dict | None:
    """Lot L4 : bons livrés non facturés depuis plus de 30 jours (module Livraisons de la structure courante)."""
    from flask import g

    from app.services import delivery_invoicing
    inst = getattr(g, "current_instance", None)
    return delivery_invoicing.stale_summary() if inst is not None and inst.has_deliveries else None


def todo(ctx, fy, settings) -> dict:
    from app.services import agent_review, sale_settlement, validation

    sales = sale_settlement.receivables_summary(fy.start_date, fy.end_date)
    return {
        "agent": agent_review.counts() if ctx.write else None,
        "drafts": validation.draft_counts()["old"] if ctx.write and ctx.bookkeeping == "double" else 0,
        "overdue": ({"count": sales["overdue_count"], "cents": sales["overdue_cents"]}
                    if sales["has_sales"] else None),
        "deliveries": stale_deliveries(),
    }


def deliveries_todo(ctx, fy, settings) -> dict:
    """Commandes confirmées à livrer, dont celles en retard sur la date souhaitée."""
    from app.services import customer_orders

    orders = customer_orders.to_deliver()
    return {"orders": len(orders), "late": sum(1 for o in orders if customer_orders.is_late(o))}
