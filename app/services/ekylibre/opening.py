"""À-nouveaux calculés d'une restauration Ekylibre (lot RE2, claudedocs/design_restauration_ekylibre.md § 5).

Ekylibre n'a jamais clôturé les exercices des sauvegardes visées : aucune écriture de report n'existe. L'écriture
d'ouverture est donc calculée au premier jour repris :
- comptes de bilan (classes 1 à 5) : solde cumulé de toutes les lignes antérieures, compte par compte (le détail
  par tiers est conservé : un compte par tiers dans Ekylibre) ;
- résultats antérieurs (autres classes), jamais affectés, regroupés selon la forme juridique (D-R1) :
  entreprise individuelle → 108 ; société → résultat de l'exercice précédent en 120 / 129, plus anciens en
  110 / 119 ; forme inconnue → 12 pour le tout, signalé.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta

from app.services.ekylibre.data import EkyData, cents, day

ROUNDING_TOLERANCE = 100   # centimes : écart d'arrondi des à-nouveaux absorbé, au-delà contrôle bloquant
INDIVIDUAL_FORMS = {"EI", "EIRL", "ME", "AE", "EXPLOITANT", "INDIVIDUAL"}
RESULT_LABELS = {"108": "Compte de l'exploitant", "110": "Report à nouveau - solde créditeur",
                 "119": "Report à nouveau - solde débiteur", "12": "Résultat de l'exercice",
                 "120": "Résultat de l'exercice - bénéfice", "129": "Résultat de l'exercice – perte"}


def describe(amount: int) -> str:
    """Solde des comptes de résultat (débit − crédit) en mots : crédit = bénéfice, débit = perte."""
    return f"{'perte' if amount > 0 else 'bénéfice'} de {abs(amount) / 100:,.2f} €".replace(",", " ").replace(".", ",")


def _balance_sheet(number: str | None) -> bool:
    return bool(number) and number[0] in "12345"


@dataclass
class Opening:
    balances: Counter = field(default_factory=Counter)   # numéro Ekylibre → solde (classes 1 à 5, non nuls)
    results: list = field(default_factory=list)          # (code Lyvre, libellé, montant signé)
    legal_form: str = ""
    notes: list = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(self.balances.values()) + sum(amount for _c, _l, amount in self.results)


def needed(data: EkyData, profile) -> bool:
    """Profil standard, antériorité dans la sauvegarde, et pas d'écriture de report d'Ekylibre au premier jour."""
    from app.services.ekylibre.checks import opening_entries
    return (profile is not None and not profile.is_sci and data.has_history_before(data.start)
            and not opening_entries(data))


def last_report(data: EkyData):
    """Jour du dernier report d'Ekylibre avant le premier jour repris (à-nouveau d'un exercice clôturé ou saisi par
    le centre comptable), ou None. Ce report résume tout ce qui le précède : le cumul repart de lui, sinon les soldes
    des exercices clôturés seraient comptés deux fois (constat Graines et Pépins, 04/12/2026)."""
    from app.services.ekylibre.checks import is_opening
    days = [day(e["printed_on"]) for e in data.rows["journal_entries"]
            if day(e["printed_on"]) < data.start and e["id"] not in data.excluded_entry_ids and is_opening(data, e)]
    return max(days, default=None)


def compute(data: EkyData) -> Opening:
    since = last_report(data)
    before = data.balances_before(data.start, since=since)
    opening = Opening(balances=Counter({n: v for n, v in before.items() if _balance_sheet(n) and v}))
    if since is not None:
        opening.notes.append(f"Cumul à partir du report d'Ekylibre du {since:%d/%m/%Y} : les écritures antérieures y "
                             "sont résumées.")
    for entry in data.excluded_entries():
        amount = sum(cents(i["real_debit"]) for i in data.items_by_entry[entry["id"]])
        total = f"{amount / 100:,.2f}".replace(",", " ").replace(".", ",")
        opening.notes.append(f"Écriture {entry['number']} du {day(entry['printed_on']):%d/%m/%Y} "
                             f"({(entry.get('name') or '—').strip()}, {total} € au débit) écartée du calcul, à la demande.")
    result = sum(v for n, v in before.items() if not _balance_sheet(n))
    # Lignes d'Ekylibre à plus de deux décimales : arrondies au centime, une écriture peut ne plus être équilibrée.
    # Le petit écart cumulé va aux résultats antérieurs ; au-delà de la tolérance, le contrôle reste bloquant.
    residue = sum(before.values())
    if residue and abs(residue) <= ROUNDING_TOLERANCE:
        result -= residue
        opening.notes.append(f"Écart d'arrondi de {residue / 100:.2f} € (montants d'Ekylibre à plus de deux décimales) "
                             "porté aux résultats antérieurs.")
    company = data.own_company() or {}
    legal = (company.get("legal_position_code") or "").strip().upper()
    opening.legal_form = legal
    if not result:
        return opening
    if legal in INDIVIDUAL_FORMS:
        opening.results.append(("108", RESULT_LABELS["108"], result))
        opening.notes.append(f"Résultats antérieurs ({describe(result)}) portés au compte de l'exploitant (108), "
                             "entreprise individuelle (D-R1).")
    elif legal:
        previous = data.fiscal_year(data.start - timedelta(days=1))
        last = sum(v for n, v in data.balances_before(data.start, previous["id"], since=since).items()
                   if not _balance_sheet(n)) if previous else 0
        older = result - last
        if last:
            code = "120" if last < 0 else "129"
            opening.results.append((code, RESULT_LABELS[code], last))
        if older:
            code = "110" if older < 0 else "119"
            opening.results.append((code, RESULT_LABELS[code], older))
        opening.notes.append(f"Résultats antérieurs de la société ({legal}) : exercice précédent en 120 / 129 "
                             f"({describe(last)}), plus anciens en report à nouveau ({describe(older)}), à affecter (D-R1).")
    else:
        opening.results.append(("12", RESULT_LABELS["12"], result))
        opening.notes.append(f"Forme juridique absente dans Ekylibre : résultats antérieurs non affectés "
                             f"({describe(result)}) portés en 12, à affecter avec l'expert-comptable (D-R1).")
    return opening


def account_ids(data: EkyData, opening: Opening) -> set[str]:
    numbers = set(opening.balances)
    return {a["id"] for a in data.rows["accounts"] if a["number"] in numbers}
