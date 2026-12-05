"""Export et import d'une Instance (format ``lyvre-instance/1`` ; doc/provisioning.md).

Archive ``.zip`` :

- ``database.db`` : copie de la base SQLite de l'Instance (API de sauvegarde de SQLite, cohérente) ;
- ``uploads/…`` : pièces jointes de l'Instance ;
- ``manifest.json`` : format, version du schéma (révision Alembic), Instance (slug, libellé, plan
  comptable, tenue, mode), date, nombre de lignes de chaque table, SHA-256 de chaque fichier.

Les exports sont rangés dans ``<instance>/exports/<farm_id>/`` (volume ``lyvre-data``, sauvegardé par
restic ; ek-sonde y lit l'âge du dernier export) et gardés ``KEEP_DAYS`` jours.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath

import requests
from flask import current_app

from app.extensions import db
from app.models import Instance
from app.models.provisioning import ProvisioningJob

FORMAT = "lyvre-instance/1"
MANIFEST = "manifest.json"
ARCHIVE_DB = "database.db"
ARCHIVE_UPLOADS = "uploads/"
KEEP_DAYS = 7
LINK_HOURS = 24
MAX_ARCHIVE_BYTES = 2 * 1024 * 1024 * 1024
MAX_MEMBERS = 50_000
MAX_UNCOMPRESSED = 4 * 1024 * 1024 * 1024
DOWNLOAD_PATH = "/api/v1/provisioning/exports/"


class ArchiveError(Exception):
    pass


# --- Schéma -------------------------------------------------------------------------------------

def _script():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config()
    cfg.set_main_option("script_location", str(Path(current_app.root_path).parent / "migrations"))
    return ScriptDirectory.from_config(cfg)


def schema_head() -> str:
    return _script().get_current_head()


def schema_of(conn: sqlite3.Connection) -> str | None:
    try:
        row = conn.execute("SELECT version_num FROM alembic_version").fetchone()
    except sqlite3.DatabaseError:
        return None
    return row[0] if row else None


def schema_relation(version: str | None) -> str:
    """``same``, ``older`` (révision connue, avant la tête) ou ``unknown`` (plus récente ou étrangère)."""
    head = schema_head()
    if version == head:
        return "same"
    if not version:
        return "unknown"
    script = _script()
    try:
        script.get_revision(version)
    except Exception:  # noqa: BLE001 — révision absente de ce code : schéma plus récent
        return "unknown"
    ancestors = {rev.revision for rev in script.walk_revisions(head, "base")}
    return "older" if version in ancestors else "unknown"


def table_counts(path: Path) -> dict[str, int]:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        tables = [name for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return {t: conn.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in tables if t != "alembic_version"}
    finally:
        conn.close()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# --- Export -------------------------------------------------------------------------------------

def exports_dir(farm_id: str) -> Path:
    path = Path(current_app.instance_path) / "exports" / farm_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def build_export(inst: Instance, farm_id: str) -> dict:
    """Écrit l'archive de l'Instance dans exports/<farm_id>/ ; renvoie chemin, taille, empreinte, manifeste."""
    from app.services.attachments import STAGING_DIR, uploads_dir_for
    from app.services.instance_provisioning import database_file_for_url

    src_path = database_file_for_url(inst.database_url)
    if src_path is None or not src_path.exists():
        raise ArchiveError("Base de l'instance introuvable (export réservé aux instances SQLite).")
    stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S%f")
    target = exports_dir(farm_id) / f"{inst.slug}-{stamp}.zip"
    with tempfile.TemporaryDirectory(prefix="lyvre-export-") as tmp:
        db_copy = Path(tmp) / ARCHIVE_DB
        src = sqlite3.connect(str(src_path))
        try:
            dst = sqlite3.connect(str(db_copy))
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()
        conn = sqlite3.connect(str(db_copy))
        try:
            schema = schema_of(conn)
        finally:
            conn.close()
        files = {ARCHIVE_DB: _sha256(db_copy)}
        uploads = uploads_dir_for(inst.slug)
        members: list[tuple[Path, str]] = []
        if uploads.is_dir():
            for path in sorted(uploads.rglob("*")):
                relative = path.relative_to(uploads)
                if path.is_file() and not path.is_symlink() and relative.parts[0] != STAGING_DIR:
                    name = ARCHIVE_UPLOADS + relative.as_posix()
                    members.append((path, name))
                    files[name] = _sha256(path)
        manifest = {
            "format": FORMAT, "lyvre_version": current_app.config.get("APP_VERSION"), "schema": schema,
            "instance": {"slug": inst.slug, "label": inst.label, "chart": inst.chart, "bookkeeping": inst.bookkeeping,
                         "has_associates": inst.has_associates, "has_deliveries": inst.has_deliveries,
                         "data_mode": inst.data_mode, "integrations": inst.integrations},
            "farm_id": farm_id, "exported_at": datetime.utcnow().isoformat() + "Z",
            "counts": table_counts(db_copy), "files": files,
        }
        partial = target.with_suffix(".zip.partial")
        try:
            with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=1))
                archive.write(db_copy, ARCHIVE_DB)
                for path, name in members:
                    archive.write(path, name)
            os.replace(partial, target)
        finally:
            partial.unlink(missing_ok=True)
    return {"path": str(target), "size": target.stat().st_size, "sha256": _sha256(target),
            "manifest": {"format": FORMAT, "schema": manifest["schema"], "counts": manifest["counts"]}}


def prune_exports(farm_id: str, keep_days: int = KEEP_DAYS) -> int:
    limit = datetime.utcnow() - timedelta(days=keep_days)
    removed = 0
    for path in exports_dir(farm_id).glob("*.zip"):
        if datetime.utcfromtimestamp(path.stat().st_mtime) < limit:
            path.unlink(missing_ok=True)
            removed += 1
    return removed


# --- Lien signé, à usage unique ----------------------------------------------------------------

def _link_hash(token: str) -> str:
    key = (os.environ.get("EXPORT_SIGNING_KEY") or current_app.config.get("SECRET_KEY") or "").encode()
    return hmac.new(key, token.encode(), hashlib.sha256).hexdigest()


def new_link(job: ProvisioningJob) -> tuple[str, datetime]:
    """Nouveau lien (le précédent est annulé) ; seul le haché est gardé."""
    token = secrets.token_urlsafe(32)
    job.download_hash = _link_hash(token)
    job.download_expires_at = datetime.utcnow() + timedelta(hours=LINK_HOURS)
    db.session.commit()
    base = (current_app.config.get("APP_BASE_URL") or "").rstrip("/")
    return f"{base}{DOWNLOAD_PATH}{job.id}/download?token={token}", job.download_expires_at


def consume_link(job: ProvisioningJob, token: str) -> Path:
    """Fichier de l'export si le lien est valide ; le lien ne sert qu'une fois. Lève ArchiveError (410)."""
    if (not token or not job.download_hash or not job.download_expires_at
            or not hmac.compare_digest(job.download_hash, _link_hash(token))):
        raise ArchiveError("Lien de téléchargement invalide ou déjà utilisé.")
    if job.download_expires_at < datetime.utcnow():
        raise ArchiveError("Lien de téléchargement expiré.")
    path = Path((job.result_dict() or {}).get("path") or "")
    if not path.is_file():
        raise ArchiveError("Export effacé.")
    job.download_hash = None
    db.session.commit()
    return path


# --- Import -------------------------------------------------------------------------------------

def check_import_url(url: str) -> None:
    """Seul un lien d'export Lyvre est suivi : ``https://…/api/v1/provisioning/exports/<id>/download?token=…``."""
    from urllib.parse import urlparse

    parsed = urlparse(url or "")
    path = PurePosixPath(parsed.path)
    allowed = ("https",) if not current_app.config.get("TESTING") else ("https", "http")
    if (parsed.scheme not in allowed or not parsed.netloc or not parsed.path.startswith(DOWNLOAD_PATH)
            or path.name != "download" or "token=" not in (parsed.query or "")):
        raise ArchiveError("Lien d'import refusé : seul un lien de téléchargement d'export Lyvre est accepté.")


# Téléchargement (remplaçable par les tests : `deps["fetch"](url, dest)`).
def _fetch(url: str, dest: Path) -> None:
    with requests.get(url, stream=True, timeout=(10, 300), allow_redirects=False) as res:
        if res.status_code != 200:
            raise ArchiveError(f"Téléchargement de l'export refusé ({res.status_code}).")
        size = 0
        with dest.open("wb") as out:
            for chunk in res.iter_content(1 << 20):
                size += len(chunk)
                if size > MAX_ARCHIVE_BYTES:
                    raise ArchiveError("Export trop volumineux.")
                out.write(chunk)


deps: dict = {"fetch": _fetch}


def _safe_members(archive: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    infos = archive.infolist()
    if len(infos) > MAX_MEMBERS or sum(i.file_size for i in infos) > MAX_UNCOMPRESSED:
        raise ArchiveError("Archive trop volumineuse.")
    for info in infos:
        name = PurePosixPath(info.filename)
        if (name.is_absolute() or ".." in name.parts or (info.external_attr >> 16) & 0o170000 == 0o120000
                or not (info.filename in (MANIFEST, ARCHIVE_DB) or info.filename.startswith(ARCHIVE_UPLOADS))):
            raise ArchiveError(f"Membre d'archive refusé : {info.filename}")
    return infos


def unpack(archive_path: Path, workdir: Path, sha256: str | None) -> dict:
    """Vérifie l'archive (empreinte, membres, manifeste, empreinte de chaque fichier, comptages, schéma) et
    l'extrait dans ``workdir`` ; la base est migrée si son schéma est plus ancien. Renvoie le manifeste."""
    if sha256 and not hmac.compare_digest(_sha256(archive_path), sha256.lower()):
        raise ArchiveError("Empreinte SHA-256 de l'export différente de celle annoncée.")
    try:
        archive = zipfile.ZipFile(archive_path)
    except zipfile.BadZipFile as error:
        raise ArchiveError("Archive illisible.") from error
    with archive:
        _safe_members(archive)
        try:
            manifest = json.loads(archive.read(MANIFEST))
        except (KeyError, ValueError) as error:
            raise ArchiveError("Manifeste absent ou illisible.") from error
        if manifest.get("format") != FORMAT:
            raise ArchiveError(f"Format {manifest.get('format')!r} non pris en charge (attendu {FORMAT}).")
        files = manifest.get("files") or {}
        names = {i.filename for i in archive.infolist() if not i.is_dir()} - {MANIFEST}
        if set(files) != names or ARCHIVE_DB not in names:
            raise ArchiveError("Fichiers de l'archive différents de ceux du manifeste.")
        for name in sorted(names):
            dest = workdir / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(name) as src, dest.open("wb") as out:
                shutil.copyfileobj(src, out)
            if not hmac.compare_digest(_sha256(dest), str(files[name])):
                raise ArchiveError(f"Empreinte de {name} différente du manifeste.")
    db_path = workdir / ARCHIVE_DB
    counts = table_counts(db_path)
    if counts != manifest.get("counts"):
        raise ArchiveError("Nombre de lignes différent du manifeste.")
    conn = sqlite3.connect(str(db_path))
    try:
        schema = schema_of(conn)
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        conn.close()
    if integrity != "ok":
        raise ArchiveError("Base de l'export endommagée.")
    if schema != manifest.get("schema"):
        raise ArchiveError("Version de schéma différente du manifeste.")
    relation = schema_relation(schema)
    if relation == "unknown":
        raise ArchiveError("Export d'un schéma plus récent (ou inconnu) que cette instance de Lyvre : refusé.")
    if relation == "older":
        from app.services.instance_provisioning import _run
        import sys
        _run([sys.executable, "-m", "flask", "db", "upgrade"], f"sqlite:///{db_path}")
    return manifest


def install(inst: Instance, workdir: Path, manifest: dict) -> dict:
    """Remplace la base et les pièces jointes de l'Instance par celles de l'archive vérifiée."""
    from app.services.attachments import uploads_dir_for
    from app.services.instance_provisioning import database_file_for_url
    from app.tenant import clear_engine_cache

    final = database_file_for_url(inst.database_url)
    part = Path(f"{final}.part")
    shutil.copyfile(workdir / ARCHIVE_DB, part)
    clear_engine_cache(inst.id)
    for suffix in ("-wal", "-shm", "-journal"):
        Path(f"{final}{suffix}").unlink(missing_ok=True)
    part.replace(final)
    dst = uploads_dir_for(inst.slug)
    shutil.rmtree(dst, ignore_errors=True)
    src = workdir / "uploads"
    if src.is_dir():
        shutil.copytree(src, dst)
    source = manifest.get("instance") or {}
    for field in ("chart", "bookkeeping", "has_associates", "has_deliveries", "integrations"):
        if field in source:
            setattr(inst, field, source[field])
    inst.data_mode = source.get("data_mode") if source.get("data_mode") in ("sample", "real") else "real"
    db.session.commit()
    clear_engine_cache(inst.id)
    return table_counts(final)


# --- Opérations (jobs) ------------------------------------------------------------------------

def job_export(app, farm_id: str, params: dict) -> dict:
    from .accounts import account_for

    with app.app_context():
        account = account_for(farm_id)
        if account is None:
            raise ArchiveError("Instance introuvable.")
        result = build_export(account.instance, farm_id)
        prune_exports(farm_id)
        return result


def job_import(app, farm_id: str, params: dict) -> dict:
    from .accounts import account_for
    from .sample import instance_lock

    with app.app_context():
        account = account_for(farm_id)
        if account is None:
            raise ArchiveError("Instance introuvable.")
        lock = instance_lock(account.instance_id)
    with lock, app.app_context(), tempfile.TemporaryDirectory(prefix="lyvre-import-") as tmp:
        account = account_for(farm_id)
        if account.instance.data_mode != "empty":
            raise ArchiveError("L'instance a déjà des données : import refusé.")
        archive_path = Path(tmp) / "export.zip"
        deps["fetch"](params["url"], archive_path)
        workdir = Path(tmp) / "x"
        workdir.mkdir()
        manifest = unpack(archive_path, workdir, params.get("sha256"))
        counts = install(account.instance, workdir, manifest)
        return {"counts": counts, "manifest_counts": manifest.get("counts"), "schema": manifest.get("schema"),
                "data_mode": account.instance.data_mode}


def export_view(job: ProvisioningJob, with_link: bool = True) -> dict:
    result = job.result_dict() or {}
    body = {"export_id": job.id, "farm_id": job.farm_id, "state": job.state, "error": job.error,
            "size": result.get("size"), "sha256": result.get("sha256"), "manifest": result.get("manifest"),
            "created_at": job.created_at.isoformat() + "Z",
            "finished_at": job.finished_at.isoformat() + "Z" if job.finished_at else None}
    if with_link and job.state == "done" and Path(result.get("path") or "").is_file():
        url, expires = new_link(job)
        body.update(download_url=url, download_expires_at=expires.isoformat() + "Z")
    return body


def import_view(job: ProvisioningJob) -> dict:
    result = job.result_dict() or {}
    return {"import_id": job.id, "farm_id": job.farm_id, "state": job.state, "counts": result.get("counts"),
            "error": job.error, "finished_at": job.finished_at.isoformat() + "Z" if job.finished_at else None}


def export_all(app) -> list[dict]:
    """Export nocturne : chaque Instance de billing qui porte des données réelles (``real``)."""
    from app.models.provisioning import ProvisioningAccount

    done = []
    with app.app_context():
        accounts = [(a.farm_id, a.instance.slug) for a in db.session.query(ProvisioningAccount).all()
                    if a.instance.data_mode == "real"]
    for farm_id, slug in accounts:
        with app.app_context():
            from .accounts import account_for
            result = build_export(account_for(farm_id).instance, farm_id)
            prune_exports(farm_id)
            db.session.add(ProvisioningJob(farm_id=farm_id, kind="export", state="done", params='{"nightly": true}',
                                           result=json.dumps(result), started_at=datetime.utcnow(),
                                           finished_at=datetime.utcnow()))
            db.session.commit()
            done.append({"farm_id": farm_id, "slug": slug, "size": result["size"]})
    return done

