"""Tableaux par défaut par référentiel et rôle (design § 6.1).

Lot TB1 : le défaut **reproduit l'ancien tableau** (même ordre, mêmes cellules) ; les défauts définitifs arrivent
au lot TB5, quand toutes les cellules existent. Les cellules indisponibles sont omises à la lecture (C-3) : un
défaut unique sert à toutes les structures d'un référentiel.
"""
from __future__ import annotations

from .catalog import LARGE, MEDIUM, SMALL, Context

# Ancien tableau : « À traiter » (et l'échéancier d'une exploitation), tuiles d'indicateurs, tuiles des ventes,
# budget, résultat mensuel, ventes et solde bancaire.
_INDICATORS = [("odoo_sales", SMALL), ("members", SMALL), ("result", SMALL), ("stancer_payouts", SMALL),
               ("invoiced", SMALL), ("receivables", SMALL), ("overdue", SMALL)]
_BOTTOM = [("budget", LARGE), ("chart_result", LARGE), ("chart_sales", MEDIUM), ("chart_bank", MEDIUM)]

DEFAULTS = {
    "agri": [("todo", MEDIUM), ("agenda_week", MEDIUM), *_INDICATORS, *_BOTTOM],
    "*": [("todo", LARGE), *_INDICATORS, *_BOTTOM],
}
DELIVERY_DEFAULT = [("deliveries_todo", LARGE)]


def cells_for(ctx: Context) -> list[tuple[str, str]]:
    """(type, taille) du défaut de la structure et du rôle, avant filtrage des indisponibles."""
    if ctx.delivery:
        return list(DELIVERY_DEFAULT)
    return list(DEFAULTS.get(ctx.chart or "", DEFAULTS["*"]))
