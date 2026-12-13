"""Tableaux par défaut par référentiel et rôle (design_tableau_de_bord_parametrable.md § 6.1, lot TB5).

Un défaut par référentiel, commun aux rôles de gestion (administrateur, trésorier, expert-comptable) ; le livreur a
le sien. Les cellules indisponibles sont omises à la lecture (C-3) : pas de compte bancaire, pas de vente, partie
simple… le défaut se réduit de lui-même. Un utilisateur qui a enregistré son tableau garde le sien.

Exploitation (récit 1) : « À traiter », l'échéancier, la trésorerie et le résultat tiennent sur un écran de portable.
"""
from __future__ import annotations

from .catalog import LARGE, MEDIUM, SMALL, Context

DEFAULTS = {
    "agri": [("todo", LARGE), ("agenda_week", MEDIUM), ("bank_balance", SMALL), ("result", SMALL),
             ("overdue", SMALL), ("vat_due", SMALL), ("chart_bank", MEDIUM), ("chart_result", LARGE)],
    "asso": [("todo", LARGE), ("bank_balance", SMALL), ("result", SMALL), ("members", SMALL), ("odoo_sales", SMALL),
             ("budget", MEDIUM), ("chart_result", LARGE)],
    "*": [("todo", LARGE), ("bank_balance", SMALL), ("result", SMALL), ("invoiced", SMALL), ("overdue", SMALL),
          ("chart_result", LARGE), ("chart_bank", MEDIUM)],
}
DEFAULTS["sci"] = DEFAULTS["societe"] = DEFAULTS["*"]
DELIVERY_DEFAULT = [("deliveries_todo", LARGE)]


def cells_for(ctx: Context) -> list[tuple[str, str]]:
    """(type, taille) du défaut de la structure et du rôle, avant filtrage des indisponibles."""
    if ctx.delivery:
        return list(DELIVERY_DEFAULT)
    return list(DEFAULTS.get(ctx.chart or "", DEFAULTS["*"]))
