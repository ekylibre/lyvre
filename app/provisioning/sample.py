"""Jeu d'exemple dans une Instance cliente (C-12, C-13 ; doc/provisioning.md).

- ``load`` : le GAEC JOULIN (ekylibre/demo-data, étiquette ``ref``) remplace la base de l'Instance, par le
  chargeur de la démo (``demo_load.load(target=…)``) ; l'Instance garde sa ligne, ses membres, ses accès ;
  ``data_mode = sample`` ;
- ``clear`` : base neuve (plan comptable de l'Instance), pièces jointes effacées ; ``empty`` quand billing
  la vide, ``real`` quand le titulaire choisit « Repartir à vide pour mes données ».
Les données d'un client (``real``) ne sont jamais effacées par ces opérations.
"""
from __future__ import annotations

import shutil
import threading
from pathlib import Path

from app.extensions import db
from app.models import Instance

# Source du jeu (tests : dossier local).
deps: dict = {"path": None}
_locks: dict[int, threading.Lock] = {}
_guard = threading.Lock()


class DataModeConflict(Exception):
    pass


def instance_lock(instance_id: int) -> threading.Lock:
    with _guard:
        return _locks.setdefault(instance_id, threading.Lock())


def _check_mode(inst: Instance, allowed: tuple[str, ...]) -> None:
    if inst.data_mode not in allowed:
        raise DataModeConflict(f"L'instance est en mode « {inst.data_mode} » : opération réservée aux modes "
                               f"{', '.join(allowed)}.")


def clear(app, slug: str, mode: str) -> dict:
    """Vide l'Instance : base neuve, pièces jointes effacées ; ``mode`` devient son data_mode."""
    from app.services.attachments import uploads_dir_for
    from app.services.instance_provisioning import database_file_for_url, provision_sqlite_database
    from app.tenant import clear_engine_cache

    allowed = ("empty", "sample") if mode == "empty" else ("sample",)
    with app.app_context():
        inst = db.session.query(Instance).filter_by(slug=slug).one()
        lock = instance_lock(inst.id)
    with lock, app.app_context():
        inst = db.session.query(Instance).filter_by(slug=slug).one()
        _check_mode(inst, allowed)
        final = database_file_for_url(inst.database_url)
        part = Path(f"{final}.part")
        part.unlink(missing_ok=True)
        provision_sqlite_database(f"sqlite:///{part}", chart=inst.chart)
        clear_engine_cache(inst.id)
        for suffix in ("-wal", "-shm", "-journal"):
            Path(f"{final}{suffix}").unlink(missing_ok=True)
        part.replace(final)
        shutil.rmtree(uploads_dir_for(slug), ignore_errors=True)
        inst.data_mode = mode
        db.session.commit()
        clear_engine_cache(inst.id)
    return {"cleared": True, "data_mode": mode}


def load(app, slug: str, ref: str | None) -> dict:
    from app.services import demo_load

    with app.app_context():
        inst = db.session.query(Instance).filter_by(slug=slug).one()
        lock = instance_lock(inst.id)
    with lock:
        with app.app_context():
            inst = db.session.query(Instance).filter_by(slug=slug).one()
            _check_mode(inst, ("empty", "sample"))
        return demo_load.load(ref=None if deps["path"] else (ref or "latest"), path=deps["path"], app=app, target=slug)


def _slug(app, farm_id: str) -> str:
    from .accounts import account_for
    with app.app_context():
        account = account_for(farm_id)
        if account is None:
            raise LookupError("Instance introuvable.")
        return account.instance.slug


def job_sample_load(app, farm_id: str, params: dict) -> dict:
    return load(app, _slug(app, farm_id), params.get("ref"))


def job_sample_clear(app, farm_id: str, params: dict) -> dict:
    return clear(app, _slug(app, farm_id), "empty")
