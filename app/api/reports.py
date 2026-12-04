"""États financiers (balance, grand livre, bilan, compte de résultat) et tableau de bord.
Les exports CSV / ODS du compte de résultat restent des fichiers servis par Flask."""
from flask import Response, jsonify, request, url_for

from app.models import Account, FiscalYear
from app.queries.dashboard import dashboard_data
from app.services.ledger import general_ledger
from app.services import agri_reports
from app.services import balance as balance_service
from app.services.reports import bilan_layout_key, build_bilan, build_compte_resultat, compte_resultat_rows

from app.access import current_role
from app.models.instance_membership import ROLE_ADMIN

from . import ApiError, bp, invalid, notice


def current_chart():
    from app.tenant import current_chart as chart  # import tardif : app.tenant importe l'API

    return chart()


def _fiscal_years():
    return FiscalYear.query.order_by(FiscalYear.start_date.desc()).all()


def _selected(years, default_open=True):
    """Exercice demandé (`fy_id`), sinon le plus récent ouvert (ou le plus récent)."""
    fy_id = request.args.get("fy_id", type=int)
    if fy_id:
        fy = next((f for f in years if f.id == fy_id), None)
        if fy is None:
            raise ApiError("not_found", "Exercice introuvable.", 404)
        return fy
    if default_open:
        return next((f for f in years if not f.closed), None)
    return years[0] if years else None


def _previous(fy):
    if fy is None:
        return None
    return (FiscalYear.query.filter(FiscalYear.start_date < fy.start_date)
            .order_by(FiscalYear.start_date.desc()).first())


def _fy(fy):
    return {"id": fy.id, "label": fy.label, "start_date": fy.start_date.isoformat(),
            "end_date": fy.end_date.isoformat()} if fy else None


def _meta(years, fy, prev=None):
    return {"fiscal_years": [{"value": str(f.id), "label": f.label} for f in years],
            "fiscal_year": _fy(fy), "previous": _fy(prev)}


# Page d'accueil des éditions comptables (lot NV3, claudedocs/design_navigation.md § 4) : une carte par état.
EDITIONS = [
    ("balance", "Balance", "scale", "reports.balance",
     "Mouvements et soldes de chaque compte sur l'exercice."),
    ("grand_livre", "Grand livre", "book-text", "reports.grand_livre",
     "Détail des écritures d'un compte, avec le solde progressif."),
    ("bilan", "Bilan", "landmark", "reports.bilan",
     "Actif et passif à la clôture, comparés à l'exercice précédent."),
    ("compte_resultat", "Compte de résultat", "chart-line", "reports.compte_resultat",
     "Produits et charges de l'exercice, jusqu'au résultat net."),
    ("sig", "Soldes intermédiaires de gestion", "chart-no-axes-column", "reports.sig",
     "Marge, valeur ajoutée, excédent brut d'exploitation et résultats successifs."),
    ("fec", "Export FEC", "file-text", "reports.fec",
     "Fichier des écritures comptables à tout moment, brouillards compris, sans rien valider."),
    ("plaquette", "Plaquette des comptes annuels", "book-open", "reports.plaquette",
     "Un seul PDF : couverture, sommaire, identification, états de l'exercice ; archivée après la clôture."),
]

# Éditions du lot D (F5) : écran générique `/reports/editions/<édition>` (le document des exports, affiché).
DOC_EDITIONS = [
    ("journaux", "Journaux", "book-open",
     "Écritures par journal, avec le total de chaque écriture et de chaque journal ; centralisation mensuelle."),
    ("balance-agee", "Balance âgée des tiers", "calendar-range",
     "Soldes non lettrés des clients et des fournisseurs, répartis par ancienneté de l'échéance."),
    ("immobilisations", "Liste des immobilisations", "landmark",
     "Registre par compte : valeur d'origine, amortissements antérieurs, dotation, valeur nette."),
    ("amortissements", "Simulation des amortissements", "chart-line",
     "Dotations prévues sur l'exercice et les cinq suivants, par fiche et par compte."),
    ("echeancier", "Échéancier des emprunts", "banknote",
     "Capital, intérêts et assurance de l'exercice et des cinq suivants, par emprunt ; annuités totales."),
    ("stocks", "Détail des stocks", "file-chart-column",
     "Inventaire de clôture par famille : quantité, prix unitaire, valeur."),
]


# Exports des éditions (lot B, claudedocs/design_editions_exports.md) : un fichier par édition et par format,
# construit par app/services/editions à partir des mêmes services que l'écran.
EXPORT_FORMATS = ("pdf", "xlsx", "ods", "csv")
EXPORT_LABELS = {"pdf": "PDF", "xlsx": "Excel", "ods": "LibreOffice", "csv": "CSV"}
EXPORT_EDITIONS = {"balance": "balance", "grand_livre": "grand-livre", "bilan": "bilan",
                   "compte_resultat": "compte-de-resultat", "sig": "sig"}


def export_links(edition: str, fy_id: int) -> list[dict]:
    return [{"label": EXPORT_LABELS[fmt], "format": fmt,
             "url": url_for("api.report_export", edition=edition, fmt=fmt, fy_id=fy_id)} for fmt in EXPORT_FORMATS]


@bp.route("/reports/<edition>/export.<fmt>")
def report_export(edition, fmt):
    """Fichier d'une édition (PDF, XLSX, ODS, CSV), avec les paramètres de l'écran (`fy_id`, `sort`, `subtotals`,
    `account_id` ; grand livre complet sans `account_id`). Route de l'API : connexion, rôles et clés d'API."""
    from app.services.editions import editions, render_pdf, render_tabular

    if fmt not in EXPORT_FORMATS or edition not in editions.BUILDERS:
        raise ApiError("not_found", "Édition ou format inconnu.", 404)
    years = _fiscal_years()
    fy = _selected(years)
    if fy is None:
        raise ApiError("not_found", "Aucun exercice ouvert.", 404)
    try:
        doc = editions.build(edition, fy, _previous(fy), request.args.to_dict(), current_chart())
    except balance_service.BalanceError as exc:
        raise invalid(str(exc), "sort") from None
    except editions.EditionError as exc:
        raise ApiError("not_found", str(exc), 404) from None
    content = render_pdf.render(doc) if fmt == "pdf" else render_tabular.RENDERERS[fmt](doc)
    response = Response(content, mimetype=render_tabular.MIMETYPES[fmt])
    response.headers["Content-Disposition"] = f'attachment; filename="{doc.filename}.{fmt}"'
    return response


@bp.route("/reports/")
def report_index():
    years = _fiscal_years()
    fy = _selected(years)
    chart = current_chart()
    items = []
    for key, title, icon, endpoint, summary in EDITIONS:
        if key == "fec":
            exports = fec_export_links(fy.id, "all") if fy else []
        elif key == "plaquette":
            exports = [{"label": "PDF", "format": "pdf", "url": url_for("api.report_plaquette_pdf", fy_id=fy.id)}] \
                if fy else []
        else:
            exports = export_links(EXPORT_EDITIONS[key], fy.id) if fy else []
        if fy and chart == "agri" and key in ("bilan", "compte_resultat", "sig"):
            exports.append({"label": "Classeur des états agricoles",
                            "url": url_for("exports.agri_statements_xlsx", fy_id=fy.id)})
        items.append({"key": key, "title": title, "icon": icon, "summary": summary,
                      "url": url_for(endpoint), "exports": exports})
    from app.services import stock_inventory
    for key, title, icon, summary in DOC_EDITIONS:
        if key == "stocks" and not stock_inventory.enabled():
            continue
        items.append({"key": key, "title": title, "icon": icon, "summary": summary,
                      "url": url_for("reports.edition", edition=key),
                      "exports": export_links(key, fy.id) if fy else []})
    return jsonify(items=items, meta=_meta(years, fy, _previous(fy)))


def _cell(value):
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if hasattr(value, "as_integer_ratio") and not isinstance(value, (int, float)):
        return str(value)                                      # Decimal (quantités)
    return value


def _rows(rows) -> list[dict]:
    return [{"kind": r.kind, "indent": r.indent, "cells": {k: _cell(v) for k, v in r.cells.items()}} for r in rows]


@bp.route("/reports/<edition>/view")
def report_view(edition):
    """Document d'une édition du lot D, pour l'écran : le même que les exports (mêmes lignes, mêmes totaux).
    Paramètres de l'édition (`journal_id`, `start`, `end`, `centralized`, `as_of`) ; `meta.journals` pour le choix."""
    from app.models import Journal
    from app.services.editions import editions

    if edition not in {key for key, *_ in DOC_EDITIONS}:
        raise ApiError("not_found", "Édition inconnue.", 404)
    years = _fiscal_years()
    fy = _selected(years)
    meta = {**_meta(years, fy), "journals": [{"value": str(j.id), "label": f"{j.code} — {j.label}"}
                                             for j in Journal.query.order_by(Journal.code)]}
    if fy is None:
        return jsonify(item=None, meta=meta)
    try:
        doc = editions.build(edition, fy, _previous(fy), request.args.to_dict(), current_chart())
    except editions.EditionError as exc:
        raise ApiError("not_found", str(exc), 404) from None
    return jsonify(item={
        "edition": doc.edition, "title": doc.title, "status": doc.status, "subtitle": doc.subtitle,
        "blocks": [{"title": b.title,
                    "columns": [{"key": c.key, "title": c.title, "kind": c.kind} for c in b.columns],
                    "sections": [{"title": s.title, "rows": _rows(s.rows), "footer": _rows(s.footer)}
                                 for s in b.sections]} for b in doc.blocks],
    }, meta=meta)


# Édition « Export FEC » (lot C, F4) : FEC réglementaire (.txt) et vue tableur de contrôle, sans rien valider.
FEC_FORMATS = ("txt", "xlsx", "ods", "csv")
FEC_LABELS = {"txt": "FEC (.txt)", "xlsx": "Excel", "ods": "LibreOffice", "csv": "CSV"}


def fec_export_links(fy_id: int, scope: str) -> list[dict]:
    params = {"scope": scope} if scope != "all" else {}
    return [{"label": FEC_LABELS[fmt], "format": fmt,
             "url": url_for("api.report_fec_export", fmt=fmt, fy_id=fy_id, **params)} for fmt in FEC_FORMATS]


def _fec_edition(fy):
    from app.services.editions import fec_edition
    try:
        scope = fec_edition.parse_scope(request.args.get("scope"))
    except ValueError as exc:
        raise invalid(str(exc), "scope") from None
    return scope, fec_edition


@bp.route("/reports/fec")
def report_fec():
    """Synthèse de l'Export FEC avant téléchargement (F4.5) : lignes, écritures, totaux, contrôles et relecture.
    `scope` : `all` (validées et brouillards, défaut) ou `validated`. Aucune écriture n'est validée."""
    years = _fiscal_years()
    fy = _selected(years)
    meta = _meta(years, fy)
    if fy is None:
        return jsonify(item=None, meta=meta)
    scope, fec_edition = _fec_edition(fy)
    try:
        edition = fec_edition.produce(fy, scope)
    except fec_edition.FecUnavailable as exc:
        return jsonify(item={"scope": scope, "available": False, "errors": exc.errors, "warnings": exc.warnings,
                             "problems": [], "exports": []}, meta=meta)
    return jsonify(item={
        "scope": scope, "available": True, "errors": [], "warnings": edition.warnings, "problems": edition.problems,
        "filename": edition.filename, "provisional": edition.provisional, "frozen": edition.frozen,
        "sha256": edition.sha256, "drafts": edition.drafts,
        "stats": {"lines": edition.lines, "entries": edition.entries, "total_debit_cents": edition.total_debit_cents,
                  "total_credit_cents": edition.total_credit_cents},
        "exports": fec_export_links(fy.id, scope),
    }, meta=meta)


@bp.route("/reports/fec/export.<fmt>")
def report_fec_export(fmt):
    """FEC (.txt, ISO-8859-15, tabulation) ou sa vue tableur (XLSX, ODS, CSV), mêmes lignes et 18 colonnes."""
    from app.services.editions import render_tabular

    if fmt not in FEC_FORMATS:
        raise ApiError("not_found", "Format inconnu.", 404)
    fy = _selected(_fiscal_years())
    if fy is None:
        raise ApiError("not_found", "Aucun exercice ouvert.", 404)
    scope, fec_edition = _fec_edition(fy)
    try:
        edition = fec_edition.produce(fy, scope)
    except fec_edition.FecUnavailable as exc:
        raise ApiError("conflict", " ".join(exc.errors[:5]), 409) from None
    if fmt == "txt":
        response = Response(edition.content, mimetype="text/plain")
        response.headers["Content-Type"] = "text/plain; charset=iso-8859-15"
        name = edition.filename
    else:
        doc = fec_edition.tabular_doc(fy, edition)
        response = Response(render_tabular.RENDERERS[fmt](doc), mimetype=render_tabular.MIMETYPES[fmt])
        name = f"{doc.filename}.{fmt}"
    response.headers["Content-Disposition"] = f'attachment; filename="{name}"'
    return response


# Plaquette des comptes annuels (lot E, F6) : app/services/editions/plaquette.py.

def _plaquette_options(value):
    from app.services.editions import plaquette
    try:
        return plaquette.parse_options(value)
    except plaquette.PlaquetteError as exc:
        raise invalid(str(exc), "options") from None


@bp.route("/reports/plaquette")
def report_plaquette():
    """État de la plaquette d'un exercice : mention (provisoire, à archiver), archivage, sommaire prévu."""
    from app.services.editions import annex as annex_service, plaquette

    years = _fiscal_years()
    fy = _selected(years, default_open=False)
    meta = _meta(years, fy)
    if fy is None:
        return jsonify(item=None, meta=meta)
    archived = bool(fy.plaquette_sha256)
    statements = [title for title, _e, _p in plaquette._statements(fy, current_chart())]
    return jsonify(item={
        "final": fy.is_final, "archived": archived, "mention": plaquette.mention(fy),
        "sha256": fy.plaquette_sha256, "archived_at": fy.plaquette_archived_at.isoformat(timespec="minutes")
        if fy.plaquette_archived_at else None,
        "options": (fy.plaquette_options or "").split(",") if archived and fy.plaquette_options else [],
        "statements": statements + (["Annexe"] if annex_service.validated(fy) else []),
        "annex_status": "validated" if annex_service.validated(fy) else "draft",
        "annex_url": url_for("reports.annex", fy_id=fy.id),
        "optional": [{"value": k, "label": v} for k, v in plaquette.OPTIONAL.items()],
        "pdf_url": url_for("api.report_plaquette_pdf", fy_id=fy.id),
        "can_archive": fy.is_final and not archived and current_role() == ROLE_ADMIN,
    }, meta=meta)


@bp.route("/reports/plaquette.pdf")
def report_plaquette_pdf():
    """PDF de la plaquette ; `options` : pages optionnelles (« balance,grand-livre,journaux,balance-agee »).
    Archivée : le fichier figé, tel quel (empreinte vérifiée), les options sont ignorées."""
    from app.services.editions import plaquette

    fy = _selected(_fiscal_years(), default_open=False)
    if fy is None:
        raise ApiError("not_found", "Aucun exercice.", 404)
    options = _plaquette_options(request.args.get("options"))
    try:
        content = plaquette.content(fy, options, current_chart())
    except plaquette.PlaquetteError as exc:
        raise ApiError("conflict", str(exc), 409) from None
    response = Response(content, mimetype="application/pdf")
    response.headers["Content-Disposition"] = f'attachment; filename="{plaquette.filename(fy)}"'
    return response


@bp.route("/reports/plaquette/archive", methods=["POST"])
def report_plaquette_archive():
    """Fige la plaquette d'un exercice clôturé définitivement (administrateur). F6.9 : l'annexe validée
    est exigée, sauf `without_annex: true` explicite."""
    from app.extensions import db
    from app.services.editions import annex as annex_service, plaquette

    data = request.get_json(silent=True) or {}
    if current_role() != ROLE_ADMIN:
        raise ApiError("forbidden", "Archivage de la plaquette réservé à l'administrateur de l'instance.", 403)
    fy = db.session.get(FiscalYear, data.get("fy_id") or 0)
    if fy is None:
        raise ApiError("not_found", "Exercice introuvable.", 404)
    without_annex = data.get("without_annex") is True
    if not annex_service.validated(fy) and not without_annex:
        raise invalid("Validez l'annexe, ou cochez « Archiver sans annexe ».", "without_annex")
    options = _plaquette_options(data.get("options"))
    try:
        sha = plaquette.archive(fy, options, current_chart(), without_annex)
    except plaquette.PlaquetteError as exc:
        raise ApiError("conflict", str(exc), 409) from None
    db.session.commit()
    return jsonify(item={"sha256": sha}, notices=[notice(f"Plaquette « {fy.label} » archivée (empreinte {sha[:12]}…).")])


# Annexe des comptes annuels (lot F, F6.10) : app/services/editions/annex.py.

def _annex_fy(data=None):
    from app.extensions import db
    fy_id = (data or {}).get("fy_id") if data is not None else request.args.get("fy_id", type=int)
    fy = db.session.get(FiscalYear, fy_id or 0)
    if fy is None:
        raise ApiError("not_found", "Exercice introuvable.", 404)
    return fy


def _annex_item(fy) -> dict:
    from app.services.editions import annex as annex_service
    return {**annex_service.payload(fy), "assistant": annex_service.available(),
            "plaquette_url": url_for("reports.plaquette", fy_id=fy.id)}


def _annex_reply(fy, message=None):
    return jsonify(item=_annex_item(fy), notices=[notice(message)] if message else [])


def _annex_errors(fn):
    from functools import wraps

    @wraps(fn)
    def wrapper(*args, **kwargs):
        from app.extensions import db
        from app.services.editions.annex import AnnexError
        try:
            return fn(*args, **kwargs)
        except AnnexError as exc:
            db.session.rollback()
            raise ApiError("conflict" if exc.status == 409 else "invalid", exc.message, exc.status) from None
    return wrapper


@bp.route("/reports/annexe")
def report_annex():
    """Sections de l'annexe d'un exercice, leur origine (assistant, modifiée, saisie) et le statut. N'appelle
    jamais l'assistant (F6.10) : seule `POST /reports/annexe/draft` le fait."""
    years = _fiscal_years()
    fy = _selected(years, default_open=False)
    if fy is None:
        return jsonify(item=None, meta=_meta(years, None))
    return jsonify(item=_annex_item(fy), meta=_meta(years, fy))


@bp.route("/reports/annexe/sections/<key>", methods=["PUT"])
@_annex_errors
def report_annex_save(key):
    from flask_login import current_user

    from app.extensions import db
    from app.services.editions import annex as annex_service
    data = request.get_json(silent=True) or {}
    fy = _annex_fy(data)
    annex_service.save(fy, key, str(data.get("body_html") or ""), current_user.id)
    db.session.commit()
    return _annex_reply(fy, f"Section « {annex_service.SECTIONS[key]} » enregistrée.")


@bp.route("/reports/annexe/draft", methods=["POST"])
@_annex_errors
def report_annex_draft():
    """Pré-rédaction par l'assistant (`keys` : sections à rédiger, toutes par défaut) ; remplace leur texte."""
    from flask_login import current_user

    from app.extensions import db
    from app.services.editions import annex as annex_service
    from app.tenant import current_instance
    data = request.get_json(silent=True) or {}
    fy = _annex_fy(data)
    keys = data.get("keys") or list(annex_service.SECTIONS)
    if not isinstance(keys, list):
        raise invalid("Liste de sections attendue.", "keys")
    instance = current_instance()
    written = annex_service.draft(fy, [str(k) for k in keys], current_chart(), current_user.id,
                                  instance.slug if instance is not None else "default")
    db.session.commit()
    return _annex_reply(fy, f"{len(written)} section(s) pré-rédigée(s) par l'assistant : relisez-les avant de valider.")


@bp.route("/reports/annexe/validate", methods=["POST"])
@_annex_errors
def report_annex_validate():
    from flask_login import current_user

    from app.extensions import db
    from app.services.editions import annex as annex_service
    fy = _annex_fy(request.get_json(silent=True) or {})
    annex_service.validate(fy, current_user.id)
    db.session.commit()
    return _annex_reply(fy, f"Annexe {fy.label} validée : elle figure dans la plaquette.")


@bp.route("/reports/annexe/reopen", methods=["POST"])
@_annex_errors
def report_annex_reopen():
    from app.extensions import db
    from app.services.editions import annex as annex_service
    fy = _annex_fy(request.get_json(silent=True) or {})
    annex_service.reopen(fy)
    db.session.commit()
    return _annex_reply(fy, f"Annexe {fy.label} rouverte : elle n'est plus dans la plaquette jusqu'à sa validation.")


@bp.route("/reports/balance")
def report_balance():
    """`sort` (`code`, `-debit_cents`…) et `subtotals` (`class,group`, appliqués au seul tri sur le code) :
    lignes calculées par `app.services.balance`, les mêmes que les exports (claudedocs/design_editions_balance.md).
    `items` (comptes, ordre du plan) garde sa forme d'origine."""
    years = _fiscal_years()
    fy = _selected(years)
    try:
        sort, descending = balance_service.parse_sort(request.args.get("sort"))
    except balance_service.BalanceError as exc:
        raise invalid(str(exc), "sort") from None
    result = balance_service.build(fy.id if fy else None, sort, descending,
                                   balance_service.parse_subtotals(request.args.get("subtotals")))
    return jsonify(
        items=[{"account_id": a.account_id, "code": a.code, "label": a.label, **a.sums.as_dict()}
               for a in result.accounts],
        lines=[line.as_dict() for line in result.lines],
        totals={**result.total.as_dict(), "balanced": result.balanced, "gaps": result.gaps},
        meta={**_meta(years, fy), "sort": f"{'-' if descending else ''}{sort}",
              "subtotals_applied": list(result.subtotals_applied)})


@bp.route("/reports/grand-livre")
def report_general_ledger():
    years = _fiscal_years()
    fy = _selected(years)
    account_id = request.args.get("account_id", type=int)
    account, rows = general_ledger(account_id, fy.id) if account_id and fy else (None, [])
    return jsonify(
        account={"id": account.id, "code": account.code, "label": account.label} if account else None,
        items=[{"entry_id": r["entry"].id, "url": url_for("entries.detail", entry_id=r["entry"].id),
                "date": r["entry"].entry_date.isoformat(), "reference": r["entry"].reference,
                "journal": r["entry"].journal.code, "label": r["line"].label or r["entry"].description,
                "debit_cents": r["line"].debit_cents, "credit_cents": r["line"].credit_cents,
                "running_cents": r["running_cents"]} for r in rows],
        meta={**_meta(years, fy), "accounts": [
            {"value": str(a.id), "label": f"{a.code} — {a.label}"}
            for a in Account.query.filter_by(is_header=False).order_by(Account.code)]},
    )


@bp.route("/reports/bilan")
def report_bilan():
    years = _fiscal_years()
    fy = _selected(years)
    prev = _previous(fy)
    layout = bilan_layout_key(current_chart())
    data = build_bilan(fy, prev, layout) if fy else {"actif": [], "passif": []}
    return jsonify(actif=data["actif"], passif=data["passif"], meta={**_meta(years, fy, prev), "layout": layout})


def _agri_only():
    if current_chart() != "agri":
        raise ApiError("not_found", "État réservé aux exploitations agricoles.", 404)


@bp.route("/reports/sig")
def report_sig():
    """Soldes intermédiaires de gestion (lot AG1.c ; tous les référentiels depuis le lot NV3, Q5)."""
    from app.services import sig

    chart = current_chart()
    years = _fiscal_years()
    fy = _selected(years)
    prev = _previous(fy)
    rows = sig.compute(fy, prev, chart) if fy else []
    export = url_for("exports.agri_statements_xlsx", fy_id=fy.id) if fy and chart == "agri" else None
    return jsonify(items=rows, meta={**_meta(years, fy, prev), "export_url": export,
                                     "method": None if chart == "agri" else sig.METHOD})


@bp.route("/reports/living-assets")
def report_living_assets():
    """Tableau des biens vivants et en-cours (annexe, art. 121-4 du titre 5)."""
    _agri_only()
    years = _fiscal_years()
    fy = _selected(years)
    prev = _previous(fy)
    data = agri_reports.living_assets_table(fy, prev) if fy else {"groups": [], "total": {"opening": 0, "closing": 0}}
    return jsonify(item=data, meta=_meta(years, fy, prev))


@bp.route("/reports/compte-de-resultat")
def report_compte_resultat():
    years = _fiscal_years()
    fy = _selected(years)
    prev = _previous(fy)
    chart = current_chart()
    rows = []
    if fy:
        for kind, label, n, p in compte_resultat_rows(build_compte_resultat(fy, prev, chart), chart):
            indent = (len(label) - len(label.lstrip())) // 2
            rows.append({"kind": kind, "label": label.strip(), "indent": indent, "n": n, "p": p})
    exports = ({fmt: url_for("api.report_export", edition="compte-de-resultat", fmt=fmt, fy_id=fy.id)
                for fmt in EXPORT_FORMATS} if fy else None)
    return jsonify(items=rows, meta={**_meta(years, fy, prev), "export_urls": exports})


def _stale_deliveries():
    from flask import g

    from app.services import delivery_invoicing
    inst = getattr(g, "current_instance", None)
    return delivery_invoicing.stale_summary() if inst is not None and inst.has_deliveries else None


@bp.route("/dashboard")
def dashboard():
    """Indicateurs et séries de l'exercice demandé (le plus récent par défaut)."""
    years = _fiscal_years()
    fy = _selected(years, default_open=False)
    if fy is None:
        return jsonify(stats=None, monthly=[], meta=_meta(years, None))
    data = dashboard_data(fy)
    from app.services import agent_review, sale_settlement, validation
    return jsonify(
        stats=data["stats"], monthly=data["monthly"],
        # Ventes : CA facturé de l'exercice, encours clients, échues (tuiles seulement s'il y a des factures).
        sales=sale_settlement.receivables_summary(fy.start_date, fy.end_date),
        # Écritures en brouillard des exercices ouverts (rappel au-delà de 3 mois, lot F1).
        drafts=validation.draft_counts(),
        # Saisies par clé d'API à vérifier (lot AK3).
        agent=agent_review.counts(),
        # Lot L4 : bons livrés non facturés depuis plus de 30 jours (module Livraisons).
        deliveries=_stale_deliveries(),
        meta=_meta(years, fy),
    )
