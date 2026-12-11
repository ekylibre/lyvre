"""Mode de tenue d'une instance (`instances.bookkeeping`) : comptabilité simplifiée (recettes et
dépenses, plans `asso` et `agri`) ou partie double.

- Simple → partie double : toujours possible, sans reprise (les opérations simples sont déjà des
  écritures en partie double). Ouvert à l'administrateur de la structure (Configuration › Structure)
  comme à l'administrateur global (fiche Instance).
- Partie double → simple : administrateur global seulement ; refusé dès qu'une écriture ne se lit
  pas en recettes / dépenses (une ligne hors classes 5, 6 et 7).

L'appelant enregistre la méta-base (`db.session.commit()`).
"""
from __future__ import annotations

from datetime import date

from flask import current_app
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.association_only import SIMPLE_CHARTS
from app.tenant import get_tenant_engine

MODES = ("double", "simple")


class BookkeepingError(Exception):
    """Changement refusé : `status` 422 (valeur ou plan) ou 409 (écritures incompatibles)."""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.message = message
        self.status = status


def ba_regime(inst) -> str | None:
    """Régime BA en cours de l'instance, lu par son propre moteur ; base illisible : None."""
    try:
        with get_tenant_engine(inst).connect() as conn:
            return conn.execute(text(
                "SELECT value FROM tax_profiles WHERE kind = 'ba_regime' AND start_date <= :on "
                "AND (end_date IS NULL OR end_date >= :on) ORDER BY start_date DESC LIMIT 1"),
                {"on": date.today()}).scalar()
    except SQLAlchemyError:
        current_app.logger.warning("Instance %s : régime BA illisible.", inst.slug, exc_info=True)
        return None


def change(inst, mode: str) -> list[tuple[str, str]]:
    """Change le mode de tenue ; renvoie les messages à afficher, `(texte, niveau)`."""
    if mode not in MODES:
        raise BookkeepingError("Mode de tenue inconnu.")
    if mode == inst.bookkeeping:
        return []
    if mode == "simple":
        if inst.chart not in SIMPLE_CHARTS:
            raise BookkeepingError("La comptabilité simplifiée est réservée aux associations et aux exploitations "
                                   "agricoles.")
        with get_tenant_engine(inst).connect() as conn:
            count = conn.execute(text(
                "SELECT COUNT(DISTINCT l.entry_id) FROM journal_lines l JOIN accounts a ON a.id = l.account_id "
                "WHERE substr(a.code, 1, 1) NOT IN ('5', '6', '7')")).scalar()
        if count:
            raise BookkeepingError(f"Retour en comptabilité simplifiée impossible : {count} écriture(s) de partie "
                                   "double (tiers, immobilisations, capitaux…) ne se lisent pas en recettes et "
                                   "dépenses.", 409)
        inst.bookkeeping = mode
        return []
    inst.bookkeeping = mode
    if inst.chart != "agri":
        return []
    if ba_regime(inst) == "micro":  # issue #2 : partie double au micro-BA, le régime ne change pas
        return [("Partie double activée : le régime reste le micro-BA (bénéfice forfaitaire, exercice civil). "
                 "La reprise d'historique (FEC, Ekylibre) est disponible.", "success")]
    # lot AG1.d : sortie du micro-BA
    return [("Sortie du micro-BA : ouvrez une période « réel » dans Structure › Fiscalité. Les créances du bilan "
             "d'ouverture sont à réintégrer au résultat (CGI art. 72 E bis).", "warning")]
