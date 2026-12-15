"""Reprise d'une sauvegarde Ekylibre demandée par billing (recette ; doc/provisioning.md).

1. ``PUT /uploads`` : billing relaie la sauvegarde (corps brut, 4 Go au plus) ; elle est écrite par morceaux
   dans ``<instance_path>/provisioning-uploads/<upload_id>.zip``, sans passer en mémoire ; un dépôt qui n'a
   pas servi au bout de 48 h est effacé ;
2. ``POST /accounts`` avec ``restore: {upload_id}`` : l'Instance créée, le dépôt rejoint le dossier de reprise
   de l'Instance (``.reprise-ekylibre/``, le même que l'écran Imports › Sauvegarde Ekylibre) et la tâche
   ``restore_ekylibre`` enchaîne l'analyse puis, sans point bloquant, la reprise ;
3. résultat de la tâche : ``{"outcome": "imported", "stats", "notes"}`` ou ``{"outcome": "blocked",
   "blocking", "checks"}`` ; l'archive reste déposée tant que la reprise n'est pas faite (relance possible par
   ``POST /accounts/{farm_id}/restore``) ; le rapport se lit dans l'écran de reprise de l'Instance.
"""
from __future__ import annotations

import hashlib
import re
import time
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

from flask import current_app, g

from app.extensions import db
from app.services.ekylibre import restore

UPLOADS = "provisioning-uploads"
ORPHAN_AFTER = 48 * 3600
UPLOAD_ID = re.compile(r"^[0-9a-f]{32}$")
NAME = "sauvegarde-ekylibre.zip"


class BackupError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def uploads_root() -> Path:
    return Path(current_app.instance_path, UPLOADS)


def upload_path(upload_id: str) -> Path:
    if not UPLOAD_ID.match(upload_id or ""):
        raise BackupError("upload_id invalide.")
    return uploads_root() / f"{upload_id}.zip"


def purge_orphans(now: float | None = None) -> int:
    """Dépôts jamais rattachés à une Instance (ou restes d'envoi interrompu) : effacés après 48 h."""
    root = uploads_root()
    if not root.is_dir():
        return 0
    now = now or time.time()
    removed = 0
    for path in root.iterdir():
        if path.is_file() and now - path.stat().st_mtime > ORPHAN_AFTER:
            path.unlink(missing_ok=True)
            removed += 1
    return removed


def receive(stream, length: int | None) -> dict:
    """Écrit le corps brut reçu ; contrôle taille, zip lisible et présence d'une base (.sql)."""
    if length is None:
        raise BackupError("Content-Length obligatoire.", 411)
    if length <= 0:
        raise BackupError("Sauvegarde vide.")
    if length > restore.MAX_UPLOAD:
        raise BackupError("Sauvegarde trop volumineuse (4 Go au plus).", 413)
    purge_orphans()
    root = uploads_root()
    root.mkdir(parents=True, exist_ok=True)
    upload_id = uuid.uuid4().hex
    partial = root / f"{upload_id}.zip.part"
    digest, size = hashlib.sha256(), 0
    try:
        with partial.open("wb") as out:
            while True:
                chunk = stream.read(restore.CHUNK)
                if not chunk:
                    break
                size += len(chunk)
                if size > restore.MAX_UPLOAD:
                    raise BackupError("Sauvegarde trop volumineuse (4 Go au plus).", 413)
                digest.update(chunk)
                out.write(chunk)
        if size != length:
            raise BackupError("Envoi incomplet : la sauvegarde reçue est tronquée.")
        _check_zip(partial)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    partial.replace(root / f"{upload_id}.zip")
    return {"upload_id": upload_id, "size": size, "sha256": digest.hexdigest()}


def _check_zip(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as zf:
            if not any(n.endswith(".sql") for n in zf.namelist()):
                raise BackupError("Archive sans base Ekylibre (aucun fichier .sql).", 422)
    except zipfile.BadZipFile:
        raise BackupError("Fichier zip illisible.", 422) from None


def check_upload(upload_id: str) -> Path:
    path = upload_path(upload_id)
    if not path.is_file():
        raise BackupError("Sauvegarde déposée introuvable (expirée ou déjà utilisée).", 409)
    return path


def _select(inst) -> None:
    """Instance courante hors requête (comme `sync_jobs._select_instance`)."""
    from app.tenant import get_tenant_engine
    g.current_instance = inst
    g.tenant_engine = get_tenant_engine(inst)


def attach(account, upload_id: str) -> dict:
    """Le dépôt rejoint le dossier de reprise de l'Instance (remplace une archive précédente)."""
    source = check_upload(upload_id)
    _select(account.instance)
    folder = restore.staging_dir()
    folder.mkdir(parents=True, exist_ok=True)
    size = source.stat().st_size
    source.replace(folder / restore.ARCHIVE)
    (folder / restore.REPORT).unlink(missing_ok=True)
    (folder / restore.STATE).unlink(missing_ok=True)
    return restore._save_state(name=NAME, size=size, uploaded_at=datetime.utcnow().isoformat(timespec="seconds"),
                               source="billing")


def archive_ready(account) -> bool:
    _select(account.instance)
    return restore.archive_path() is not None


def _blocked(blocking: int, checks: list[str]) -> dict:
    return {"outcome": "blocked", "blocking": blocking, "checks": checks[:20]}


def job_restore(app, farm_id: str, params: dict) -> dict:
    """Analyse puis reprise complète, sans action humaine si aucun point n'est bloquant."""
    from .accounts import account_for
    from .sample import instance_lock

    with app.app_context():
        account = account_for(farm_id)
        if account is None:
            raise RuntimeError("Instance introuvable.")
        lock = instance_lock(account.instance_id)
    with lock, app.app_context():
        account = account_for(farm_id)
        inst = account.instance
        _select(inst)
        if restore.archive_path() is None:
            raise RuntimeError("Aucune sauvegarde déposée pour cette instance.")
        problems = restore.blockers()
        if problems:
            return _blocked(len(problems), problems)
        options = restore._options({})                 # réglages par défaut de l'écran de reprise
        chart = inst.chart or "agri"
        restore._work_analyse(options, chart)(None)
        analysis = restore._state().get("analysis") or {}
        if analysis.get("blocking"):
            failed = [c["label"] for c in analysis.get("checks", []) if not c.get("ok") and c.get("blocking")]
            return _blocked(int(analysis["blocking"]), failed)
        result = restore._work_import(options, chart, None)(None)
        inst = account_for(farm_id).instance
        inst.data_mode = "real"
        db.session.commit()
        notes = result.pop("notes", 0)
        return {"outcome": "imported", "stats": result, "notes": notes}
