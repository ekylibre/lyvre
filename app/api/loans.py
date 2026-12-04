"""Registre des emprunts (F7a, claudedocs/design_emprunts.md) : fiches, tableau d'amortissement calculé ou importé
du tableau de la banque, rapprochement avec la comptabilité."""
from datetime import date

from flask import jsonify, request

from app.extensions import db
from app.models import Account, FiscalYear, Loan
from app.services import loans

from . import ApiError, bp, get_or_404, json_body, notice


def _error(exc: loans.LoanError):
    db.session.rollback()
    return ApiError("validation_error", str(exc), exc.status, {exc.field: str(exc)} if exc.field else None)


def _accounts(*prefixes):
    query = (Account.query.filter(Account.is_header.is_(False), db.or_(*[Account.code.like(f"{p}%") for p in prefixes]))
             .order_by(Account.code))
    return [{"value": str(a.id), "label": f"{a.code} — {a.label}"} for a in query]


def _meta():
    return {"periods": [{"value": k, "label": v[0]} for k, v in loans.PERIODS.items()],
            "methods": [{"value": k, "label": v} for k, v in loans.METHODS.items()],
            "deferrals": [{"value": k, "label": v} for k, v in loans.DEFERRALS.items()],
            "loan_accounts": _accounts("16"), "interest_accounts": _accounts("66"),
            "insurance_accounts": _accounts("61", "62")}


def _fiscal_year():
    fy_id = request.args.get("fy_id", type=int)
    return (db.session.get(FiscalYear, fy_id) if fy_id else None) or (
        FiscalYear.query.filter(FiscalYear.start_date <= date.today()).order_by(FiscalYear.start_date.desc()).first()
        or FiscalYear.query.order_by(FiscalYear.start_date.desc()).first())


@bp.route("/loans")
def loans_list():
    rows = Loan.query.order_by(Loan.start_date.desc(), Loan.id.desc()).all()
    fy = _fiscal_year()
    return jsonify(items=[loans.payload(l) for l in rows], meta=_meta(),
                   reconciliation=loans.reconciliation(fy) if fy is not None and rows else None)


@bp.route("/loans", methods=["POST"])
def loans_create():
    try:
        loan = loans.save(None, json_body())
    except loans.LoanError as exc:
        raise _error(exc) from None
    db.session.commit()
    return jsonify(item=loans.payload(loan, with_schedule=True), notices=[notice(f"Emprunt « {loan.label} » créé.")]), 201


@bp.route("/loans/<int:loan_id>")
def loans_get(loan_id):
    return jsonify(item=loans.payload(get_or_404(Loan, loan_id, "Emprunt introuvable."), with_schedule=True), meta=_meta())


@bp.route("/loans/<int:loan_id>", methods=["PATCH"])
def loans_update(loan_id):
    loan = get_or_404(Loan, loan_id, "Emprunt introuvable.")
    current = loans.payload(loan)
    ids = {"account_id": loan.account_id, "interest_account_id": loan.interest_account_id,
           "insurance_account_id": loan.insurance_account_id}
    try:
        loans.save(loan, {**current, **ids, **json_body()})
    except loans.LoanError as exc:
        raise _error(exc) from None
    db.session.commit()
    return jsonify(item=loans.payload(loan, with_schedule=True), notices=[notice("Emprunt enregistré.")])


@bp.route("/loans/<int:loan_id>", methods=["DELETE"])
def loans_delete(loan_id):
    loan = get_or_404(Loan, loan_id, "Emprunt introuvable.")
    db.session.delete(loan)
    db.session.commit()
    return jsonify(notices=[notice("Emprunt supprimé.")])


@bp.route("/loans/<int:loan_id>/bank-schedule", methods=["POST"])
def loans_bank_schedule(loan_id):
    """Tableau de la banque collé (texte) : remplace le tableau calculé ; `dry_run` pour l'aperçu."""
    loan = get_or_404(Loan, loan_id, "Emprunt introuvable.")
    body = json_body()
    try:
        if body.get("dry_run"):
            rows, warnings = loans.parse_bank_schedule(str(body.get("text") or ""), loan.principal_cents)
            return jsonify(count=len(rows), warnings=warnings,
                           totals={k: sum(r[k] for r in rows) for k in ("principal_cents", "interest_cents", "insurance_cents")})
        warnings = loans.import_bank_schedule(loan, str(body.get("text") or ""))
    except loans.LoanError as exc:
        raise _error(exc) from None
    db.session.commit()
    return jsonify(item=loans.payload(loan, with_schedule=True), warnings=warnings,
                   notices=[notice(f"Tableau de la banque importé ({len(loan.installments)} échéances).")])


@bp.route("/loans/<int:loan_id>/computed-schedule", methods=["POST"])
def loans_computed_schedule(loan_id):
    """Retour au tableau calculé depuis la fiche."""
    loan = get_or_404(Loan, loan_id, "Emprunt introuvable.")
    loans.back_to_computed(loan)
    db.session.commit()
    return jsonify(item=loans.payload(loan, with_schedule=True), notices=[notice("Tableau recalculé depuis la fiche.")])
