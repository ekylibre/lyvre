"""Anciennes adresses des exports du compte de résultat (CSV, ODS) : redirigées vers les exports des éditions de
l'API (lot B, claudedocs/design_editions_exports.md § 6, décision E6), qui passent par les gardes de l'API. Les
états financiers sont des pages de la SPA (app/spa_routes.json) alimentées par app/api/reports.py."""
from flask import Blueprint, redirect, request, url_for
from flask_login import login_required

bp = Blueprint("reports", __name__, url_prefix="/reports")


def _export(fmt):
    params = {"fy_id": request.args["fy_id"]} if request.args.get("fy_id") else {}
    return redirect(url_for("api.report_export", edition="compte-de-resultat", fmt=fmt, **params))


@bp.route("/compte-de-resultat.csv")
@login_required
def compte_resultat_csv():
    return _export("csv")


@bp.route("/compte-de-resultat.ods")
@login_required
def compte_resultat_ods():
    return _export("ods")
