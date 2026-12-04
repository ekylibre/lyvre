"""Balance de l'exercice : lignes affichées (comptes, sous-totaux, total), tri et contrôle (lot A,
claudedocs/design_editions_balance.md).

Une seule fonction (`build`) pour l'écran et, au lot B, pour les exports : mêmes lignes, même ordre.
L'ordre des comptes est celui du plan : comparaison des codes caractère par caractère (401 < 40109 < 4011 < 411
< 703), jamais numérique.
"""
import unicodedata
from dataclasses import dataclass, field

from app.models import Account
from app.services.ledger import trial_balance

SORTS = ("code", "label", "debit_cents", "credit_cents", "balance_debit_cents", "balance_credit_cents")
SUBTOTALS = ("class", "group")  # classe (1 chiffre), regroupement (3 chiffres)
AMOUNTS = ("debit_cents", "credit_cents", "balance_debit_cents", "balance_credit_cents")


@dataclass(frozen=True)
class Sums:
    debit_cents: int = 0
    credit_cents: int = 0
    balance_debit_cents: int = 0
    balance_credit_cents: int = 0

    def __add__(self, other: "Sums") -> "Sums":
        return Sums(*(getattr(self, k) + getattr(other, k) for k in AMOUNTS))

    def as_dict(self) -> dict:
        return {k: getattr(self, k) for k in AMOUNTS}


@dataclass(frozen=True)
class Line:
    kind: str            # "account" | "group" | "class" | "total"
    key: str             # "a:<id>" | "g:401" | "c:4" | "total"
    code: str
    label: str
    sums: Sums
    account_id: int | None = None

    def as_dict(self) -> dict:
        return {"kind": self.kind, "key": self.key, "code": self.code, "label": self.label,
                "account_id": self.account_id, **self.sums.as_dict()}


@dataclass(frozen=True)
class Balance:
    accounts: list[Line]
    lines: list[Line]
    total: Sums
    gaps: dict = field(default_factory=dict)
    subtotals_applied: tuple = ()

    @property
    def balanced(self) -> bool:
        return not any(self.gaps.values())


class BalanceError(ValueError):
    pass


def parse_sort(value: str | None) -> tuple[str, bool]:
    """« -debit_cents » → (« debit_cents », True). Colonne inconnue : `BalanceError`."""
    value = (value or "code").strip()
    descending = value.startswith("-")
    column = value.lstrip("-")
    if column not in SORTS:
        raise BalanceError(f"Tri inconnu : {column}.")
    return column, descending


def parse_subtotals(value: str | None) -> frozenset[str]:
    """« class,group » → {« class », « group »} ; valeurs inconnues ignorées."""
    return frozenset(v.strip() for v in (value or "").split(",") if v.strip() in SUBTOTALS)


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()


def _sentence(label: str) -> str:
    """Libellés de classe du plan en majuscules (« COMPTES DE TIERS ») → « Comptes de tiers »."""
    return label[:1].upper() + label[1:].lower() if label and label.isupper() else (label or "")


def _header_labels(codes: set[str]) -> dict[str, str]:
    if not codes:
        return {}
    rows = Account.query.filter(Account.code.in_(codes)).all()
    return {a.code: _sentence(a.label) for a in rows}


def _sum(lines) -> Sums:
    total = Sums()
    for line in lines:
        total = total + line.sums
    return total


def _subtotal(kind: str, code: str, labels: dict, members: list[Line]) -> Line:
    name = labels.get(code)
    prefix = f"Total {code}" if kind == "group" else f"Total classe {code}"
    return Line(kind, f"{kind[0]}:{code}", code, f"{prefix} — {name}" if name else prefix, _sum(members))


def _with_subtotals(accounts: list[Line], subtotals: frozenset[str], descending: bool) -> list[Line]:
    """Comptes dans l'ordre du plan (inversé si `descending`), chaque sous-total sous son groupe."""
    classes: dict[str, dict[str, list[Line]]] = {}
    for line in accounts:  # déjà dans l'ordre du plan
        classes.setdefault(line.code[:1], {}).setdefault(line.code[:3], []).append(line)
    labels = _header_labels(set(classes) | {g for groups in classes.values() for g in groups})

    def order(items):
        return list(reversed(items)) if descending else list(items)

    out = []
    for class_code in order(classes):
        groups = classes[class_code]
        members = []
        for group_code in order(groups):
            group = groups[group_code]
            out.extend(order(group))
            members.extend(group)
            if "group" in subtotals and len(group) >= 2:
                out.append(_subtotal("group", group_code, labels, group))
        if "class" in subtotals:
            out.append(_subtotal("class", class_code, labels, members))
    return out


def build(fy_id: int | None, sort: str = "code", descending: bool = False,
          subtotals: frozenset[str] = frozenset()) -> Balance:
    """Lignes de la balance de l'exercice. Sous-totaux seulement pour le tri sur le code (sinon ignorés) ;
    total général toujours en dernière ligne."""
    if sort not in SORTS:
        raise BalanceError(f"Tri inconnu : {sort}.")
    rows, _ = trial_balance(fy_id) if fy_id else ([], None)
    accounts = sorted((Line("account", f"a:{r['account'].id}", r["account"].code or "", r["account"].label or "",
                            Sums(r["debit_cents"], r["credit_cents"], r["balance_debit"], r["balance_credit"]),
                            r["account"].id) for r in rows), key=lambda line: line.code)
    total = _sum(accounts)
    applied = tuple(s for s in SUBTOTALS if s in subtotals) if sort == "code" else ()
    if sort == "code":
        lines = _with_subtotals(accounts, frozenset(applied), descending)
    elif sort == "label":  # tri stable : à égalité, l'ordre du plan est gardé, même en décroissant
        lines = sorted(accounts, key=lambda line: _fold(line.label), reverse=descending)
    else:
        lines = sorted(accounts, key=lambda line: getattr(line.sums, sort), reverse=descending)
    lines.append(Line("total", "total", "", "Total général", total))
    gaps = {"movements": total.debit_cents - total.credit_cents,
            "balances": total.balance_debit_cents - total.balance_credit_cents}
    return Balance(accounts, lines, total, gaps, applied)
