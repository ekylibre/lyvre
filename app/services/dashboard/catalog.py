"""Catalogue des types de cellules du tableau de bord (design § 4).

Le serveur décide quelles cellules existent pour la structure et le rôle (`available`), et calcule leurs données ;
l'écran associe un composant à chaque type. Lot TB1 : les cellules de l'ancien tableau seulement.

`settings_schema` (lot TB2) : `{nom: {"label", "kind", "default"?, ...}}` ;
- `kind: "choice"` : valeur parmi `choices` (`[{"value", "label"}]`) ;
- `kind: "option"` : identifiant choisi dans une liste de `GET /dashboard/settings-options` nommée par `source`
  (`bank_accounts`, `loans`, `activities`, `campaigns`, `calculators`) ; absent ou nul : valeur par défaut.
`since` : version d'apparition de la cellule (pastille « Nouveau » du catalogue) ; `None` pour les cellules de
l'ancien tableau, qui ne sont pas nouvelles.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .cells import calculators, charts, finance, indicators, todo

SMALL, MEDIUM, LARGE = "small", "medium", "large"
SIZES = (SMALL, MEDIUM, LARGE)
FAMILIES = {"todo": "À traiter", "agenda": "Échéancier", "indicators": "Indicateurs", "charts": "Graphiques",
            "calculators": "Calculettes"}


@dataclass(frozen=True)
class Context:
    """Structure courante et rôle de l'utilisateur : ce qui décide de la disponibilité d'une cellule."""
    chart: str | None
    bookkeeping: str
    role: str | None
    integrations: frozenset = frozenset()
    has_deliveries: bool = False
    # Lot TB3 : données sans lesquelles une cellule n'a rien à montrer (lues dans la base de la structure).
    has_bank_accounts: bool = False
    has_loans: bool = False
    has_activities: bool = False

    @property
    def delivery(self) -> bool:
        from app.models.instance_membership import ROLE_DELIVERY
        return self.role == ROLE_DELIVERY

    @property
    def write(self) -> bool:
        from app.access import permissions
        return bool(permissions(self.role).get("write")) and not self.delivery


def _accounting(ctx: Context) -> bool:
    """Cellules de gestion : tout rôle sauf le livreur."""
    return not ctx.delivery


def _double(ctx: Context) -> bool:
    return _accounting(ctx) and ctx.bookkeeping == "double"


def _agri(ctx: Context) -> bool:
    return _accounting(ctx) and ctx.chart == "agri"


# Réglages communs (lot TB3, format en tête du module).
PERIOD = {"label": "Période", "kind": "choice", "default": "fy",
          "choices": [{"value": "fy", "label": "Exercice choisi"}, {"value": "rolling12", "label": "12 derniers mois"}]}
BANK_ACCOUNT = {"label": "Compte", "kind": "option", "source": "bank_accounts", "default": None}
TB3 = TB4 = "2026.12.5"
CALCULATOR = {"label": "Calculette", "kind": "option", "source": "calculators", "default": None}


def _calculators(ctx: Context) -> bool:
    """Au moins une calculette pour ce type de structure (comme le menu Outils)."""
    from app.services import calculators as calc
    return _accounting(ctx) and ctx.chart in calc.charts_covered()


@dataclass(frozen=True)
class CellType:
    key: str
    family: str
    label: str
    description: str
    sizes: tuple
    default_size: str
    data: Callable
    available: Callable = _accounting
    link: str | None = None
    settings_schema: dict = field(default_factory=dict)
    since: str | None = None

    def public(self) -> dict:
        return {"key": self.key, "family": self.family, "label": self.label, "description": self.description,
                "sizes": list(self.sizes), "default_size": self.default_size, "settings_schema": self.settings_schema,
                "link": self.link, "since": self.since}


TYPES: dict[str, CellType] = {t.key: t for t in (
    CellType("todo", "todo", "À traiter", "Factures échues, brouillard ancien, saisies à vérifier, livraisons à "
             "facturer, trésorerie négative prévue.", (MEDIUM, LARGE), LARGE, todo.todo),
    CellType("agenda_week", "agenda", "Échéancier de la semaine", "Échéances en retard, de la semaine et à préparer.",
             (MEDIUM, LARGE), MEDIUM, indicators.agenda_week,
             available=lambda ctx: _accounting(ctx) and ctx.chart == "agri", link="/agenda/"),
    CellType("odoo_sales", "indicators", "Ventes de l'exercice", "Caisse et factures Odoo.", (SMALL,), SMALL,
             indicators.odoo_sales, available=lambda ctx: _accounting(ctx) and "odoo" in ctx.integrations),
    CellType("members", "indicators", "Adhésions", "Adhérents de l'exercice.", (SMALL,), SMALL, indicators.members,
             available=lambda ctx: _accounting(ctx) and ctx.chart == "asso"),
    CellType("result", "indicators", "Résultat courant", "Exploitation et financier, sur l'exercice.",
             (SMALL, MEDIUM), SMALL, indicators.result, link="/reports/"),
    CellType("stancer_payouts", "indicators", "Versements Stancer", "Reçus sur l'exercice.", (SMALL,), SMALL,
             indicators.stancer_payouts, available=lambda ctx: _accounting(ctx) and "stancer" in ctx.integrations),
    CellType("invoiced", "indicators", "Facturé", "Factures émises de l'exercice, HT, avoirs déduits.", (SMALL,),
             SMALL, indicators.invoiced, link="/sales/"),
    CellType("receivables", "indicators", "Encours clients", "Restant dû des factures émises.", (SMALL,), SMALL,
             indicators.receivables, link="/sales/"),
    CellType("overdue", "indicators", "Factures échues", "Factures à relancer.", (SMALL,), SMALL,
             indicators.overdue, link="/sales/?overdue=1"),
    CellType("budget", "indicators", "Budget", "Charges et produits réalisés par rapport au budget à date.",
             (MEDIUM, LARGE), MEDIUM, indicators.budget, link="/budget/tracking"),
    CellType("chart_result", "charts", "Résultat mensuel", "Produits, charges et net par mois.", (MEDIUM, LARGE),
             LARGE, charts.chart_result, link="/reports/", settings_schema={"period": PERIOD}),
    CellType("chart_sales", "charts", "Ventes mensuelles", "Ventes (70x), caisse et factures Odoo par mois.",
             (MEDIUM, LARGE), MEDIUM, charts.chart_sales, link="/sales/", settings_schema={"period": PERIOD}),
    CellType("chart_bank", "charts", "Solde bancaire", "Solde de fin de mois de tous les comptes ou d'un compte.",
             (MEDIUM, LARGE), MEDIUM, charts.chart_bank, link="/bank-accounts/",
             settings_schema={"bank_account_id": BANK_ACCOUNT, "period": PERIOD}),
    # ---- lot TB3
    CellType("bank_balance", "indicators", "Trésorerie", "Solde comptable d'un compte ou de tous (caisses "
             "comprises), à la fin de l'exercice (au plus aujourd'hui).", (SMALL, MEDIUM), SMALL, finance.bank_balance,
             available=lambda ctx: _accounting(ctx) and ctx.has_bank_accounts, link="/bank-accounts/",
             settings_schema={"bank_account_id": BANK_ACCOUNT}, since=TB3),
    CellType("vat_due", "indicators", "TVA due", "TVA à payer (ou crédit), déclarée et en cours.", (SMALL,),
             SMALL, finance.vat_due, available=_double, link="/vat-returns/", since=TB3),
    CellType("stock", "indicators", "Stocks", "Valeur du dernier inventaire de clôture.", (SMALL, MEDIUM), SMALL,
             finance.stock, available=lambda ctx: _double(ctx) and ctx.chart == "agri", link="/inventory/", since=TB3),
    CellType("pac_aids", "indicators", "Aides PAC", "Aides acquises et reçues d'une campagne.", (SMALL, MEDIUM),
             SMALL, finance.pac_aids, available=_agri, link="/aids/",
             settings_schema={"campaign": {"label": "Campagne", "kind": "option", "source": "campaigns",
                                           "default": None}}, since=TB3),
    CellType("loans", "indicators", "Emprunts", "Capital restant dû et prochaine échéance.", (SMALL, MEDIUM), MEDIUM,
             finance.loans, available=lambda ctx: _accounting(ctx) and ctx.has_loans, link="/loans/",
             settings_schema={"loan_id": {"label": "Emprunt", "kind": "option", "source": "loans", "default": None}},
             since=TB3),
    CellType("chart_margins", "charts", "Marges par activité", "Produit, marge brute et résultat de chaque "
             "activité de l'exercice.", (MEDIUM, LARGE), LARGE, finance.chart_margins,
             available=lambda ctx: _agri(ctx) and ctx.has_activities, link="/activities/margins",
             settings_schema={"activity_id": {"label": "Activité", "kind": "option", "source": "activities",
                                              "default": None},
                              "campaign": {"label": "Campagne", "kind": "option", "source": "campaigns",
                                           "default": None}}, since=TB3),
    CellType("deliveries_todo", "todo", "Livraisons à faire", "Commandes confirmées à livrer, dont en retard.",
             (MEDIUM, LARGE), LARGE, todo.deliveries_todo,
             available=lambda ctx: ctx.has_deliveries and (ctx.delivery or ctx.write),
             link="/customer-orders/to-deliver"),
    # ---- lot TB4
    CellType("calculator", "calculators", "Calculette", "Résultat d'une calculette : sur vos données, ou sur votre "
             "dernière simulation ; échéance des calculettes réglementaires.", (SMALL, MEDIUM), SMALL,
             calculators.calculator, available=_calculators, settings_schema={"code": CALCULATOR}, since=TB4),
)}


def context() -> Context:
    """Contexte de la requête courante (structure sélectionnée, rôle de l'utilisateur)."""
    from flask import g

    from app.access import current_role
    from app.menu_config import DEFAULT_CHART
    from app.services import external_config

    inst = getattr(g, "current_instance", None)
    if inst is None:
        return Context(chart=DEFAULT_CHART, bookkeeping="double", role=current_role())
    chart = inst.chart or DEFAULT_CHART
    enabled = frozenset(s for s in external_config.applicable(chart) if s in inst.enabled_integrations())
    return Context(chart=chart, bookkeeping=inst.bookkeeping or "double", role=current_role(),
                   integrations=enabled, has_deliveries=bool(inst.has_deliveries), **_present())


def _present() -> dict:
    """Présence de comptes bancaires, d'emprunts et d'activités dans la base de la structure (lot TB3)."""
    from app.extensions import db
    from app.models import BankAccount, Loan
    from app.models.analytic import Activity

    def exists(model, *where):
        return db.session.query(db.session.query(model).filter(*where).exists()).scalar()
    return {"has_bank_accounts": exists(BankAccount), "has_loans": exists(Loan),
            "has_activities": exists(Activity, Activity.archived.is_(False))}


def get(key: str) -> CellType | None:
    return TYPES.get(key)


def available_types(ctx: Context) -> list[CellType]:
    return [t for t in TYPES.values() if t.available(ctx)]


def is_available(key: str, ctx: Context) -> bool:
    cell = TYPES.get(key)
    return cell is not None and bool(cell.available(ctx))
