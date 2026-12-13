"""Tableau de bord paramétrable (lot TB1, claudedocs/design_tableau_de_bord_parametrable.md § 7).

- `GET /dashboard/layout` : tableau de l'utilisateur (ou le défaut), catalogue des cellules disponibles et
  exercices ;
- `GET /dashboard/cells/<type>` : données d'une cellule (une requête par cellule : une cellule lente ou en erreur
  n'empêche pas les autres) ; 404 si le type est indisponible pour la structure ou le rôle.

Lot TB2 (mode « Modifier ») :
- `PUT /dashboard/layout` : enregistre le tableau (422 avec `fields` s'il est refusé) ;
- `DELETE /dashboard/layout` : revient au tableau par défaut ;
- `GET /dashboard/settings-options` : listes de choix des réglages des cellules.
En démonstration (`LYVRE_DEMO`), le compte est partagé : le tableau d'un visiteur vit dans sa session Flask (cookie
signé), jamais dans `user_settings` (NFR-8).

L'ancien `GET /dashboard` (app/api/reports.py) reste servi jusqu'au lot TB5.
"""
import json

from flask import current_app, g, jsonify, request, session as flask_session
from flask_login import current_user

from app.extensions import db
from app.services import user_settings
from app.services.dashboard import catalog, layout

from . import ApiError, bp, json_body
from .reports import _fiscal_years, _meta, _selected

DEMO_SESSION_KEY = "demo_dashboard"     # {str(instance_id): tableau}
DEMO_MAX_BYTES = 2500                   # le cookie de session tient en 4 Ko


def _demo() -> bool:
    return bool(current_app.config.get("LYVRE_DEMO"))


def _stored():
    """Tableau enregistré de l'utilisateur pour la structure courante (`None` : défaut)."""
    if _demo():
        return flask_session.get(DEMO_SESSION_KEY, {}).get(str(g.current_instance.id))
    return user_settings.read(user_settings.for_current_user(), "dashboard")


def _store(board) -> None:
    """Enregistre le tableau (`None` : retour au défaut)."""
    if _demo():
        stored = dict(flask_session.get(DEMO_SESSION_KEY, {}))
        if board is None:
            stored.pop(str(g.current_instance.id), None)
        else:
            stored[str(g.current_instance.id)] = board
        flask_session[DEMO_SESSION_KEY] = stored
        return
    user_settings.save(current_user, dashboard=board)


def _fiscal_year():
    years = _fiscal_years()
    return years, _selected(years, default_open=False)


@bp.route("/dashboard/layout")
def dashboard_layout():
    ctx = catalog.context()
    board, is_default = layout.for_user(ctx, _stored())
    years, fy = _fiscal_year()
    return jsonify(layout=board, is_default=is_default,
                   catalog=[t.public() for t in catalog.available_types(ctx)], meta=_meta(years, fy))


@bp.route("/dashboard/cells/<string:cell_type>")
def dashboard_cell(cell_type):
    ctx = catalog.context()
    kind = catalog.get(cell_type)
    if kind is None or not kind.available(ctx):
        raise ApiError("not_found", "Cellule indisponible pour cette structure.", 404)
    _years, fy = _fiscal_year()
    data = kind.data(ctx, fy, layout.parse_settings(kind, request.args)) if fy is not None else None
    return jsonify(data=data, link=kind.link)


@bp.route("/dashboard/layout", methods=["PUT"])
def dashboard_layout_save():
    """Enregistre le tableau de l'utilisateur (lot TB2, FR-3) ; `{layout}` ou directement `{version, cells}`."""
    body = json_body()
    payload = body.get("layout", body)
    ctx = catalog.context()
    try:
        board = layout.validate(payload, ctx)
    except layout.LayoutError as exc:
        raise ApiError("validation_error", str(exc), status=422, fields=exc.fields)
    if _demo() and len(json.dumps(board, separators=(",", ":")).encode()) > DEMO_MAX_BYTES:
        raise ApiError("validation_error", "Démonstration : tableau trop volumineux pour être gardé.", status=422,
                       fields={"cells": "Retirez quelques cellules."})
    _store(board)
    return jsonify(layout=board, is_default=False)


@bp.route("/dashboard/layout", methods=["DELETE"])
def dashboard_layout_reset():
    """Revient au tableau par défaut (lot TB2, FR-3)."""
    _store(None)
    return jsonify(layout=layout.default_layout(catalog.context()), is_default=True)


@bp.route("/dashboard/settings-options")
def dashboard_settings_options():
    """Listes de choix des réglages des cellules (design § 7) ; vides si la structure n'en a pas."""
    from app.models import BankAccount, Loan
    from app.models.analytic import Activity
    from app.services import calculators

    chart = catalog.context().chart
    bank = [{"value": str(b.id), "label": b.label} for b in db.session.query(BankAccount).order_by(BankAccount.label)]
    loans = [{"value": str(x.id), "label": x.label} for x in db.session.query(Loan).order_by(Loan.label)]
    activities, campaigns = [], []
    if chart == "agri":
        activities = [{"value": str(a.id), "label": a.name}
                      for a in db.session.query(Activity).filter_by(archived=False).order_by(Activity.name)]
        from app.services import aids
        campaigns = [{"value": str(year), "label": str(year)} for year in aids.campaigns()]   # mêmes que l'écran Aides
    from app.services.dashboard.cells.calculators import group
    tools = sorted(({"value": m.SPEC.code, "label": m.SPEC.title, "group": calculators.CATEGORIES[m.SPEC.category],
                     "kind": group(m, chart), "number": m.SPEC.number}
                    for m in calculators.registry().values() if chart in m.SPEC.charts),
                   key=lambda t: (list(calculators.CATEGORIES.values()).index(t["group"]), t["number"]))
    return jsonify(bank_accounts=bank, loans=loans, activities=activities, campaigns=campaigns, calculators=tools)
