"""Registre des emprunts (F7a, claudedocs/design_emprunts.md) : fiches, tableau d'amortissement calculé ou importé
du tableau de la banque, rapprochement avec la comptabilité (capital restant dû, intérêts de l'exercice)."""
from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.extensions import db
from app.models import Account, FiscalYear, JournalEntry, JournalLine, Loan, LoanInstallment
from app.services.ledger_errors import LedgerError
from app.services.recurrence import add_months

PERIODS = {"month": ("Mensuelle", 12, 1), "quarter": ("Trimestrielle", 4, 3), "semester": ("Semestrielle", 2, 6),
           "year": ("Annuelle", 1, 12)}            # libellé, échéances par an, mois entre deux échéances
METHODS = {"annuity": "Échéances constantes", "linear": "Amortissement constant du capital"}
DEFERRALS = {"partial": "Partiel (intérêts seuls)", "total": "Total (intérêts capitalisés)"}
SOURCES = {"computed": "Calculé", "bank": "Tableau de la banque", "ekylibre": "Repris d'Ekylibre"}
MAX_PERIODS = 600


class LoanError(LedgerError):
    def __init__(self, message, field=None, status=422):
        super().__init__(message)
        self.field, self.status = field, status


# ------------------------------------------------------------------ calcul

def _cents(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def due_dates(loan: Loan) -> list[date]:
    step = PERIODS[loan.period][2]
    first = loan.first_due_date or add_months(loan.start_date, step)
    return [add_months(first, step * i, first.day) for i in range(loan.duration_periods)]


def schedule(loan: Loan) -> list[dict]:
    """Tableau d'amortissement calculé (sans l'enregistrer) : une ligne par échéance."""
    per_year = PERIODS[loan.period][1]
    rate = Decimal(str(loan.rate_percent or 0)) / 100 / per_year
    if loan.insurance_cents is not None:
        insurance = loan.insurance_cents
    else:
        insurance = _cents(Decimal(loan.principal_cents) * Decimal(str(loan.insurance_rate_percent or 0))
                           / 100 / per_year)
    deferral = min(loan.deferral_periods or 0, loan.duration_periods - 1)
    amortizing = loan.duration_periods - deferral
    remaining = loan.principal_cents
    annuity = linear_part = None
    rows = []
    for index, due in enumerate(due_dates(loan)):
        interest = _cents(Decimal(remaining) * rate)
        row = {"due_date": due, "insurance_cents": insurance}
        if index < deferral:
            if loan.deferral_kind == "total":           # intérêts capitalisés : seule l'assurance est payée
                remaining += interest
                rows.append({**row, "principal_cents": 0, "interest_cents": 0, "remaining_cents": remaining})
            else:                                       # intérêts seuls
                rows.append({**row, "principal_cents": 0, "interest_cents": interest, "remaining_cents": remaining})
            continue
        if index == loan.duration_periods - 1:
            part = remaining                            # la dernière échéance solde le capital
        elif loan.method == "linear":
            if linear_part is None:
                linear_part = _cents(Decimal(remaining) / amortizing)
            part = linear_part
        else:
            if annuity is None:
                annuity = (_cents(Decimal(remaining) * rate / (1 - (1 + rate) ** -amortizing)) if rate
                           else _cents(Decimal(remaining) / amortizing))
            part = annuity - interest
        part = max(min(part, remaining), 0)
        remaining -= part
        rows.append({**row, "principal_cents": part, "interest_cents": interest, "remaining_cents": remaining})
    return rows


def store_schedule(loan: Loan, rows: list[dict]) -> None:
    loan.installments.clear()
    db.session.flush()
    for position, row in enumerate(rows, 1):
        loan.installments.append(LoanInstallment(
            position=position, due_date=row["due_date"], principal_cents=row["principal_cents"],
            interest_cents=row["interest_cents"], insurance_cents=row.get("insurance_cents") or 0,
            remaining_cents=row["remaining_cents"]))


def recompute(loan: Loan) -> None:
    """Tableau calculé : régénéré. Importé ou repris : inchangé (il fait foi)."""
    if loan.schedule_source == "computed":
        store_schedule(loan, schedule(loan))


# ------------------------------------------------------------------ fiche

def _int(data, key, label, minimum=0, maximum=None, required=True):
    raw = data.get(key)
    if raw in (None, ""):
        if required:
            raise LoanError(f"{label} : obligatoire.", key)
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise LoanError(f"{label} : nombre entier attendu.", key) from None
    if value < minimum or (maximum is not None and value > maximum):
        raise LoanError(f"{label} : hors limites.", key)
    return value


def _percent(data, key, label, required=False):
    raw = data.get(key)
    if raw in (None, ""):
        if required:
            raise LoanError(f"{label} : obligatoire.", key)
        return None
    try:
        value = Decimal(str(raw).replace(",", ".").replace("%", "").strip())
    except InvalidOperation:
        raise LoanError(f"{label} : nombre attendu.", key) from None
    if value < 0 or value >= 100:
        raise LoanError(f"{label} : entre 0 et 100 %.", key)
    return value


def _date(data, key, label, required=True):
    raw = data.get(key)
    if raw in (None, ""):
        if required:
            raise LoanError(f"{label} : obligatoire.", key)
        return None
    try:
        return date.fromisoformat(str(raw))
    except ValueError:
        raise LoanError(f"{label} : date invalide.", key) from None


def _account(data, key, label, prefixes, required=False):
    account_id = data.get(key)
    if account_id in (None, ""):
        if required:
            raise LoanError(f"{label} : obligatoire.", key)
        return None
    try:
        account = db.session.get(Account, int(account_id))
    except (TypeError, ValueError):
        account = None
    if account is None or account.is_header or not account.code.startswith(prefixes):
        raise LoanError(f"{label} : compte {' ou '.join(p + '…' for p in prefixes)} attendu.", key)
    return account.id


def _choice(data, key, choices, default):
    value = data.get(key) or default
    if value not in choices:
        raise LoanError("Valeur inconnue.", key)
    return value


def save(loan: Loan | None, data: dict) -> Loan:
    """Crée ou modifie une fiche (sans commit) et régénère le tableau calculé."""
    label = str(data.get("label") or "").strip()
    if not label:
        raise LoanError("Objet de l'emprunt : obligatoire.", "label")
    principal = _int(data, "principal_cents", "Capital emprunté", minimum=1)
    duration = _int(data, "duration_periods", "Nombre d'échéances", minimum=1, maximum=MAX_PERIODS)
    deferral = _int(data, "deferral_periods", "Différé", maximum=MAX_PERIODS, required=False) or 0
    if deferral >= duration:
        raise LoanError("Le différé doit laisser au moins une échéance d'amortissement.", "deferral_periods")
    start = _date(data, "start_date", "Date de déblocage")
    first = _date(data, "first_due_date", "Première échéance", required=False)
    if first is not None and first <= start:
        raise LoanError("La première échéance suit le déblocage.", "first_due_date")
    values = {
        "rate_percent": _percent(data, "rate_percent", "Taux", required=True),
        "period": _choice(data, "period", PERIODS, "month"),
        "method": _choice(data, "method", METHODS, "annuity"),
        "deferral_kind": _choice(data, "deferral_kind", DEFERRALS, "partial"),
        "insurance_rate_percent": _percent(data, "insurance_rate_percent", "Taux d'assurance"),
        "insurance_cents": _int(data, "insurance_cents", "Assurance par échéance", required=False),
        "account_id": _account(data, "account_id", "Compte d'emprunt", ("16",), required=True),
        "interest_account_id": _account(data, "interest_account_id", "Compte d'intérêts", ("66",)),
        "insurance_account_id": _account(data, "insurance_account_id", "Compte d'assurance", ("61", "62")),
    }
    if loan is None:
        loan = Loan()
        db.session.add(loan)
    loan.label = label[:200]
    loan.lender = str(data.get("lender") or "").strip()[:200] or None
    loan.number = str(data.get("number") or "").strip()[:60] or None
    loan.principal_cents, loan.duration_periods, loan.deferral_periods = principal, duration, deferral
    loan.start_date, loan.first_due_date = start, first
    for key, value in values.items():
        setattr(loan, key, value)
    loan.notes = str(data.get("notes") or "").strip() or None
    db.session.flush()
    recompute(loan)
    return loan


def back_to_computed(loan: Loan) -> None:
    loan.schedule_source = "computed"
    recompute(loan)


# ------------------------------------------------------------------ tableau de la banque

_DATE_FR = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})$")


def _parse_date(text: str) -> date | None:
    text = text.strip()
    match = _DATE_FR.match(text)
    try:
        if match:
            d, m, y = (int(x) for x in match.groups())
            return date(y + 2000 if y < 100 else y, m, d)
        return date.fromisoformat(text)
    except ValueError:
        return None


def _parse_amount(text: str) -> int | None:
    """« 1 234,56 », « 1234.56 », « 1,234.56 », « 12 € » → centimes ; vide → None."""
    value = re.sub(r"[\s  €]", "", text or "")
    if not value:
        return None
    if "," in value and "." in value:
        value = value.replace(",", "") if value.rfind(".") > value.rfind(",") else value.replace(".", "").replace(",", ".")
    else:
        value = value.replace(",", ".")
    try:
        return _cents(Decimal(value) * 100)
    except InvalidOperation:
        raise LoanError(f"Montant illisible : « {text.strip()} ».", "text") from None


def parse_bank_schedule(text: str, principal_cents: int) -> tuple[list[dict], list[str]]:
    """Lignes « date ; capital ; intérêts ; assurance ; restant dû » (en-têtes et lignes vides ignorés) ;
    renvoie les échéances et les avertissements."""
    rows, warnings = [], []
    remaining = principal_cents
    for number, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        cells = re.split(r"\t|;", line)
        due = _parse_date(cells[0])
        if due is None:
            if rows:
                raise LoanError(f"Ligne {number} : date illisible (« {cells[0].strip()} »).", "text")
            continue                                            # en-tête
        if len(cells) < 3:
            raise LoanError(f"Ligne {number} : date, capital et intérêts attendus.", "text")
        principal = _parse_amount(cells[1]) or 0
        interest = _parse_amount(cells[2]) or 0
        insurance = (_parse_amount(cells[3]) or 0) if len(cells) > 3 else 0
        remaining -= principal
        given = _parse_amount(cells[4]) if len(cells) > 4 else None
        if given is not None and given != remaining:
            warnings.append(f"Ligne {number} : restant dû de la banque {given / 100:.2f} €, "
                            f"calculé {remaining / 100:.2f} € (celui de la banque est retenu).")
            remaining = given
        rows.append({"due_date": due, "principal_cents": principal, "interest_cents": interest,
                     "insurance_cents": insurance, "remaining_cents": remaining})
    if not rows:
        raise LoanError("Aucune échéance lue : une ligne par échéance, date ; capital ; intérêts.", "text")
    if any(b["due_date"] <= a["due_date"] for a, b in zip(rows, rows[1:])):
        raise LoanError("Les échéances doivent être dans l'ordre des dates.", "text")
    total = sum(r["principal_cents"] for r in rows)
    if total != principal_cents:
        warnings.append(f"Capital du tableau {total / 100:.2f} € ; capital de la fiche {principal_cents / 100:.2f} €.")
    return rows, warnings


def import_bank_schedule(loan: Loan, text: str) -> list[str]:
    rows, warnings = parse_bank_schedule(text, loan.principal_cents)
    loan.schedule_source = "bank"
    store_schedule(loan, rows)
    return warnings


# ------------------------------------------------------------------ lecture

def remaining_at(loan: Loan, day: date) -> int:
    """Capital restant dû le jour `day` (après les échéances de ce jour) ; 0 avant le déblocage."""
    if day < loan.start_date:
        return 0
    passed = [i for i in loan.installments if i.due_date <= day]
    return passed[-1].remaining_cents if passed else loan.principal_cents


def between(loan: Loan, start: date, end: date) -> list[LoanInstallment]:
    return [i for i in loan.installments if start <= i.due_date <= end]


def _account_payload(account):
    return {"id": account.id, "code": account.code, "label": account.label} if account else None


def payload(loan: Loan, with_schedule: bool = False, today: date | None = None) -> dict:
    today = today or date.today()
    upcoming = next((i for i in loan.installments if i.due_date >= today), None)
    last = loan.installments[-1] if loan.installments else None
    item = {
        "id": loan.id, "label": loan.label, "lender": loan.lender, "number": loan.number,
        "principal_cents": loan.principal_cents, "rate_percent": float(loan.rate_percent or 0),
        "period": loan.period, "period_label": PERIODS[loan.period][0], "duration_periods": loan.duration_periods,
        "start_date": loan.start_date.isoformat(),
        "first_due_date": loan.first_due_date.isoformat() if loan.first_due_date else None,
        "deferral_periods": loan.deferral_periods, "deferral_kind": loan.deferral_kind, "method": loan.method,
        "insurance_rate_percent": float(loan.insurance_rate_percent) if loan.insurance_rate_percent is not None else None,
        "insurance_cents": loan.insurance_cents,
        "account": _account_payload(loan.account), "interest_account": _account_payload(loan.interest_account),
        "insurance_account": _account_payload(loan.insurance_account),
        "schedule_source": loan.schedule_source, "schedule_source_label": SOURCES[loan.schedule_source],
        "notes": loan.notes,
        "remaining_cents": remaining_at(loan, today),
        "next_due": {"date": upcoming.due_date.isoformat(), "total_cents": upcoming.total_cents} if upcoming else None,
        "end_date": last.due_date.isoformat() if last else None,
    }
    if with_schedule:
        rows = loan.installments
        item["installments"] = [{"position": i.position, "due_date": i.due_date.isoformat(),
                                 "principal_cents": i.principal_cents, "interest_cents": i.interest_cents,
                                 "insurance_cents": i.insurance_cents, "total_cents": i.total_cents,
                                 "remaining_cents": i.remaining_cents} for i in rows]
        totals = {k: sum(getattr(i, k) for i in rows) for k in ("principal_cents", "interest_cents", "insurance_cents")}
        item["totals"] = {**totals, "total_cents": sum(totals.values())}
    return item


# ------------------------------------------------------------------ rapprochement (F7.3)

def _ledger(fy: FiscalYear, account_ids) -> dict[int, int]:
    """Solde débiteur par compte sur les écritures de l'exercice (à-nouveaux compris)."""
    if not account_ids:
        return {}
    rows = (db.session.query(JournalLine.account_id, db.func.sum(JournalLine.debit_cents - JournalLine.credit_cents))
            .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
            .filter(JournalEntry.fiscal_year_id == fy.id, JournalLine.account_id.in_(list(account_ids)))
            .group_by(JournalLine.account_id))
    return {account_id: int(total or 0) for account_id, total in rows}


def reconciliation(fy: FiscalYear) -> dict:
    """Capital restant dû au dernier jour de l'exercice contre le solde des comptes d'emprunt ; intérêts des
    échéances de l'exercice contre le solde des comptes d'intérêts. Par compte (un compte peut porter plusieurs
    emprunts)."""
    capital: dict[int, dict] = {}
    interest: dict[int, dict] = {}
    for loan in Loan.query.order_by(Loan.start_date).all():
        row = capital.setdefault(loan.account_id, {"account": loan.account, "schedule_cents": 0, "loans": []})
        row["schedule_cents"] += remaining_at(loan, fy.end_date)
        row["loans"].append(loan.label)
        if loan.interest_account_id:
            row = interest.setdefault(loan.interest_account_id,
                                      {"account": loan.interest_account, "schedule_cents": 0, "loans": []})
            row["schedule_cents"] += sum(i.interest_cents for i in between(loan, fy.start_date, fy.end_date))
            row["loans"].append(loan.label)
    balances = _ledger(fy, set(capital) | set(interest))

    def rows(table, sign):
        out = []
        for account_id, row in sorted(table.items(), key=lambda kv: kv[1]["account"].code):
            ledger = sign * balances.get(account_id, 0)
            out.append({"account": _account_payload(row["account"]), "loans": row["loans"],
                        "schedule_cents": row["schedule_cents"], "ledger_cents": ledger,
                        "gap_cents": ledger - row["schedule_cents"]})
        return out
    return {"fiscal_year": {"id": fy.id, "label": fy.label, "end_date": fy.end_date.isoformat()},
            "capital": rows(capital, -1), "interest": rows(interest, 1)}
