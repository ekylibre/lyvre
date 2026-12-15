"""Routes du provisioning (contrat commun v1 de la plateforme ; doc/provisioning.md).

Blueprint à part, sous ``/api/v1/provisioning`` : ni session, ni CSRF, ni clé d'API (``app/api_auth.py``
laisse passer ce préfixe) ; chaque route exige le jeton de billing (``token.check``), sauf ``/health``
et le téléchargement d'un export (lien signé). Erreurs en ``application/problem+json``.
"""
from __future__ import annotations

import re
from functools import wraps

from flask import Blueprint, current_app, g, jsonify, request, send_file

from app.extensions import csrf, db

from . import accounts, archive, backup, jobs, purge, sample, token
from . import assistant as platform_assistant
from .accounts import ProvisioningConflict

PREFIX = "/api/v1/provisioning"
bp = Blueprint("provisioning", __name__, url_prefix=PREFIX)
csrf.exempt(bp)

UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
ACCOUNT_FIELDS = {"status", "options", "quotas"}

jobs.HANDLERS.update({"sample_load": sample.job_sample_load, "sample_clear": sample.job_sample_clear,
                     "export": archive.job_export, "import": archive.job_import, "purge": purge.job_purge,
                     "restore_ekylibre": backup.job_restore})


def problem(status: int, title: str, detail: str | None = None, **extra):
    body = {"type": "about:blank", "title": title, "status": status, **({"detail": detail} if detail else {}), **extra}
    response = jsonify(body)
    response.status_code = status
    response.mimetype = "application/problem+json"
    return response


class Problem(Exception):
    def __init__(self, status: int, title: str, detail: str | None = None):
        super().__init__(detail or title)
        self.status, self.title, self.detail = status, title, detail


@bp.errorhandler(Problem)
def _problem(error: Problem):
    return problem(error.status, error.title, error.detail)


TITLES = {400: "Bad Request", 409: "Conflict", 411: "Length Required", 413: "Content Too Large",
          422: "Unprocessable Content"}


@bp.errorhandler(backup.BackupError)
def _backup_problem(error: backup.BackupError):
    return problem(error.status, TITLES.get(error.status, "Bad Request"), error.message)


def billing_only(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        cfg = token.config()
        if cfg is None:
            return problem(404, "Not Found", "Provisioning fermé sur cette instance de Lyvre.")
        try:
            g.billing_claims = token.check(cfg, request.headers.get("Authorization"))
        except token.TokenRefused as refused:
            response = problem(refused.status, "Unauthorized" if refused.status == 401 else "Forbidden", refused.detail)
            if refused.status == 401:
                response.headers["WWW-Authenticate"] = 'Bearer realm="lyvre-provisioning"'
            return response
        return view(*args, **kwargs)
    return wrapper


def _body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise Problem(400, "Bad Request", "Corps JSON (objet) attendu.")
    return data


def _farm_id(value) -> str:
    farm_id = str(value or "").strip().lower()
    if not UUID.match(farm_id):
        raise Problem(400, "Bad Request", "farm_id : UUID attendu.")
    return farm_id


def _account(farm_id: str):
    farm_id = _farm_id(farm_id)
    account = accounts.account_for(farm_id)
    if account is not None:
        return account
    purged = jobs.last(farm_id, "purge")
    if purged is not None and purged.state == "done":
        raise Problem(410, "Gone", "Instance purgée.")
    raise Problem(404, "Not Found", "Instance non créée par billing.")


def _validate_options(data: dict) -> None:
    if "options" in data and not (isinstance(data["options"], list) and all(isinstance(o, str) for o in data["options"])):
        raise Problem(400, "Bad Request", "options : liste de chaînes attendue.")
    if "quotas" in data and not isinstance(data["quotas"], dict):
        raise Problem(400, "Bad Request", "quotas : objet attendu.")


def _accepted(body: dict, location: str):
    response = jsonify(body)
    response.status_code = 202
    response.headers["Location"] = location
    return response


@bp.get("/health")
def health():
    return jsonify(version=current_app.config.get("APP_VERSION"), contract=1, enabled=token.config() is not None)


@bp.post("/accounts")
@billing_only
def accounts_create():
    data = _body()
    key = str(data.get("idempotency_key") or "").strip()
    if not key or len(key) > 200:
        raise Problem(400, "Bad Request", "idempotency_key obligatoire (200 caractères au plus).")
    data["idempotency_key"] = key
    data["farm_id"] = _farm_id(data.get("farm_id"))
    holder = data.get("holder")
    if not isinstance(holder, dict) or not all(str(holder.get(k) or "").strip() for k in ("issuer", "sub", "email")):
        raise Problem(400, "Bad Request", "holder : issuer, sub et email obligatoires.")
    cfg = token.config()
    if holder["issuer"].rstrip("/") != cfg.issuer:
        raise Problem(400, "Bad Request", "holder.issuer : realm d'un autre environnement.")
    _validate_options(data)
    wanted_import = data.get("import")
    wanted_restore = data.get("restore")
    if wanted_restore is not None:
        if wanted_import is not None:
            raise Problem(400, "Bad Request", "import et restore s'excluent.")
        if not isinstance(wanted_restore, dict):
            raise Problem(400, "Bad Request", "restore : {upload_id} attendu.")
        return _create_with_restore(data, str(wanted_restore.get("upload_id") or ""))
    if wanted_import is not None:
        if not isinstance(wanted_import, dict) or not wanted_import.get("url"):
            raise Problem(400, "Bad Request", "import : {url, sha256} attendu.")
        try:
            archive.check_import_url(str(wanted_import["url"]))
        except archive.ArchiveError as error:
            raise Problem(400, "Bad Request", str(error)) from None
    existing = accounts.account_for(data["farm_id"])
    if existing is not None and wanted_import is not None:
        previous = jobs.last(existing.farm_id, "import")
        if previous is None:
            raise Problem(409, "Conflict", "Instance déjà créée sans import : elle ne peut pas en recevoir un.")
        _created, view = accounts.provision_account(data)
        return _accepted({**view, "import_id": previous.id}, f"{PREFIX}/imports/{previous.id}")
    try:
        created, view = accounts.provision_account(data)
    except ProvisioningConflict as error:
        raise Problem(409, "Conflict", str(error)) from None
    if wanted_import is not None:
        job_id = jobs.start(data["farm_id"], "import", {"sha256": wanted_import.get("sha256")},
                            secret={"url": str(wanted_import["url"])})
        return _accepted({**view, "import_id": job_id}, f"{PREFIX}/imports/{job_id}")
    return jsonify(view), 201 if created else 200


def _restore_started(view: dict, job_id: str):
    return _accepted({**view, "restore_job_id": job_id}, f"{PREFIX}/jobs/{job_id}")


def _create_with_restore(data: dict, upload_id: str):
    """Instance créée avec reprise d'une sauvegarde Ekylibre déposée (idempotent : même tâche au rappel)."""
    existing = accounts.account_for(data["farm_id"])
    if existing is not None:
        previous = jobs.last(existing.farm_id, "restore_ekylibre")
        _created, view = accounts.provision_account(data)
        if previous is not None:
            return _restore_started(view, previous.id)
        if existing.instance.data_mode != "empty":
            raise Problem(409, "Conflict", "Instance déjà remplie : elle ne peut pas recevoir de reprise.")
        backup.attach(existing, upload_id)
        return _restore_started(view, jobs.start(existing.farm_id, "restore_ekylibre"))
    backup.check_upload(upload_id)
    try:
        _created, view = accounts.provision_account(data)
    except ProvisioningConflict as error:
        raise Problem(409, "Conflict", str(error)) from None
    backup.attach(accounts.account_for(data["farm_id"]), upload_id)
    return _restore_started(view, jobs.start(data["farm_id"], "restore_ekylibre"))


@bp.put("/uploads")
@billing_only
def uploads_put():
    """Dépôt d'une sauvegarde Ekylibre (corps brut, application/zip), avant la création de l'Instance."""
    return jsonify(backup.receive(request.stream, request.content_length)), 201


@bp.post("/accounts/<farm_id>/restore")
@billing_only
def accounts_restore(farm_id):
    """Relance la reprise (archive encore déposée, ou nouveau dépôt ``upload_id``)."""
    account = _account(farm_id)
    data = request.get_json(silent=True) or {}
    if account.instance.data_mode == "real":
        raise Problem(409, "Conflict", "Instance aux données réelles : reprise déjà faite.")
    if data.get("upload_id"):
        backup.attach(account, str(data["upload_id"]))
    elif not backup.archive_ready(account):
        raise Problem(409, "Conflict", "Aucune sauvegarde déposée pour cette instance.")
    job_id = jobs.start(account.farm_id, "restore_ekylibre")
    return _accepted({"job_id": job_id}, f"{PREFIX}/jobs/{job_id}")


@bp.get("/accounts/<farm_id>/assistant")
@billing_only
def accounts_assistant_get(farm_id):
    return jsonify(platform_assistant.view(_account(farm_id)))


@bp.patch("/accounts/<farm_id>/assistant")
@billing_only
def accounts_assistant(farm_id):
    """Assistant Claude fourni par la plateforme : activé (plafond mensuel en centimes, prix) ou retiré."""
    account = _account(farm_id)
    try:
        settings = platform_assistant.validate(_body())
    except platform_assistant.AssistantSettingsError as error:
        raise Problem(400, "Bad Request", str(error)) from None
    return jsonify(platform_assistant.save(account, settings))


@bp.get("/accounts/<farm_id>")
@billing_only
def accounts_get(farm_id):
    return jsonify(accounts.account_state(_account(farm_id)))


@bp.patch("/accounts/<farm_id>")
@billing_only
def accounts_patch(farm_id):
    account = _account(farm_id)
    data = _body()
    patch = {k: v for k, v in data.items() if k in ACCOUNT_FIELDS}
    if not patch:
        raise Problem(400, "Bad Request", "Au moins un champ parmi status, options, quotas.")
    if "status" in patch and patch["status"] not in ("active", "suspended"):
        raise Problem(400, "Bad Request", "status : active ou suspended.")
    _validate_options(patch)
    return jsonify(accounts.patch_account(account, patch))


@bp.delete("/accounts/<farm_id>")
@billing_only
def accounts_delete(farm_id):
    account = _account(farm_id)
    if account.instance.is_active:
        raise Problem(409, "Conflict", "Instance active : la suspendre avant de la purger.")
    job_id = jobs.start(account.farm_id, "purge")
    return _accepted({"job_id": job_id}, f"{PREFIX}/jobs/{job_id}")


@bp.get("/accounts/<farm_id>/usage")
@billing_only
def accounts_usage(farm_id):
    return jsonify(accounts.account_usage(_account(farm_id)))


@bp.get("/accounts/<farm_id>/members")
@billing_only
def accounts_members(farm_id):
    """Membres de l'instance (rapprochement des accès par billing, C-4) : e-mail, rôle, identités Ekylibre."""
    return jsonify(items=accounts.account_members(_account(farm_id)))


@bp.post("/accounts/<farm_id>/sample")
@billing_only
def accounts_sample(farm_id):
    account = _account(farm_id)
    data = _body()
    action = data.get("action")
    if action not in ("load", "clear"):
        raise Problem(400, "Bad Request", "action : load ou clear.")
    if account.instance.data_mode == "real":
        raise Problem(409, "Conflict", "Instance aux données réelles : jeu d'exemple refusé.")
    params = {"ref": str(data["ref"])} if action == "load" and data.get("ref") else {}
    job_id = jobs.start(account.farm_id, f"sample_{action}", params)
    return _accepted({"job_id": job_id}, f"{PREFIX}/jobs/{job_id}")


@bp.get("/jobs/<job_id>")
@billing_only
def jobs_get(job_id):
    job = jobs.get(job_id)
    if job is None:
        raise Problem(404, "Not Found", "Opération inconnue.")
    return jsonify(jobs.view(job))


@bp.post("/accounts/<farm_id>/exports")
@billing_only
def exports_create(farm_id):
    account = _account(farm_id)
    job_id = jobs.start(account.farm_id, "export")
    return _accepted({"export_id": job_id}, f"{PREFIX}/exports/{job_id}")


def _export_job(export_id):
    job = jobs.get(export_id)
    if job is None or job.kind != "export":
        raise Problem(404, "Not Found", "Export inconnu.")
    return job


@bp.get("/exports/<export_id>")
@billing_only
def exports_get(export_id):
    return jsonify(archive.export_view(_export_job(export_id)))


@bp.get("/exports/<export_id>/download")
def exports_download(export_id):
    if token.config() is None:
        raise Problem(404, "Not Found")
    job = _export_job(export_id)
    try:
        path = archive.consume_link(job, request.args.get("token", ""))
    except archive.ArchiveError as error:
        raise Problem(410, "Gone", str(error)) from None
    result = job.result_dict() or {}
    response = send_file(path, mimetype="application/zip", as_attachment=True, download_name=path.name,
                         max_age=0)
    response.headers["x-content-sha256"] = result.get("sha256") or ""
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("/imports/<import_id>")
@billing_only
def imports_get(import_id):
    job = jobs.get(import_id)
    if job is None or job.kind != "import":
        raise Problem(404, "Not Found", "Import inconnu.")
    return jsonify(archive.import_view(job))


def register(app) -> None:
    app.register_blueprint(bp)
