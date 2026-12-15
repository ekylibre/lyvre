"""Opérations longues du provisioning (contrat : ``202`` puis ressource à interroger).

Une ligne de ``provisioning_jobs`` (méta-base) par demande ; l'opération tourne dans un fil du processus
(gunicorn : un seul processus, plusieurs fils ; même modèle que ``app/services/sync_jobs.py``). Une
opération coupée par un redémarrage (absente des fils de ce processus) passe en échec à sa lecture
suivante : billing la redemande.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime
from typing import Callable

from flask import current_app

from app.extensions import db
from app.models.provisioning import ProvisioningJob

KINDS = ("sample_load", "sample_clear", "export", "import", "purge", "restore_ekylibre")

# Opération → fonction (app, farm_id, params) -> résultat JSON ; branchées par les modules (sample, archive, purge).
HANDLERS: dict[str, Callable] = {}
# Fils en cours (les tests les attendent) ; `SYNC` : exécution immédiate dans la requête (tests).
running: set[threading.Thread] = set()
_live: set[str] = set()   # opérations en cours dans ce processus
SYNC = {"enabled": False}
INTERRUPTED = "Interrompue par un redémarrage de Lyvre : à redemander."


def view(job: ProvisioningJob) -> dict:
    return {"job_id": job.id, "farm_id": job.farm_id, "kind": job.kind, "state": job.state,
            "result": job.result_dict(), "error": job.error,
            "created_at": job.created_at.isoformat() + "Z",
            "finished_at": job.finished_at.isoformat() + "Z" if job.finished_at else None}


def _run(app, job_id: str, kind: str, farm_id: str, params: dict) -> None:
    _live.add(job_id)
    try:
        _execute(app, job_id, kind, farm_id, params)
    finally:
        _live.discard(job_id)


def _execute(app, job_id: str, kind: str, farm_id: str, params: dict) -> None:
    with app.app_context():
        job = db.session.get(ProvisioningJob, job_id)
        job.state, job.started_at = "running", datetime.utcnow()
        db.session.commit()
        try:
            result = HANDLERS[kind](app, farm_id, params)
            job = db.session.get(ProvisioningJob, job_id)
            job.state, job.result, job.finished_at = "done", json.dumps(result, default=str), datetime.utcnow()
            db.session.commit()
        except Exception as error:  # noqa: BLE001 — l'échec est rendu à billing
            db.session.rollback()
            app.logger.warning("[provisioning] %s ferme %s : %s", kind, farm_id[:8], error)
            job = db.session.get(ProvisioningJob, job_id)
            job.state, job.error, job.finished_at = "failed", str(error)[:1000], datetime.utcnow()
            db.session.commit()
        finally:
            db.session.remove()


def start(farm_id: str, kind: str, params: dict | None = None, secret: dict | None = None) -> str:
    """Enregistre l'opération et la lance ; `secret` est passé sans être écrit en base (lien signé d'un import)."""
    if kind not in HANDLERS:
        raise ValueError(f"Opération non disponible : {kind}")
    job = ProvisioningJob(farm_id=farm_id, kind=kind, params=json.dumps(params or {}))
    db.session.add(job)
    db.session.commit()
    _live.add(job.id)
    app = current_app._get_current_object()
    args = (app, job.id, kind, farm_id, {**(params or {}), **(secret or {})})
    if SYNC["enabled"]:
        _run(*args)
        return job.id
    thread = threading.Thread(target=_tracked, args=args, daemon=True, name=f"provisioning-{kind}")
    running.add(thread)
    thread.start()
    return job.id


def _tracked(*args) -> None:
    try:
        _run(*args)
    finally:
        running.discard(threading.current_thread())


def wait_all(timeout: float = 300) -> None:
    for thread in list(running):
        thread.join(timeout)


def get(job_id: str) -> ProvisioningJob | None:
    job = db.session.get(ProvisioningJob, job_id)
    if job is not None and job.state in ("queued", "running") and job.id not in _live:
        job.state, job.error, job.finished_at = "failed", INTERRUPTED, datetime.utcnow()
        db.session.commit()
    return job


def last(farm_id: str, kind: str) -> ProvisioningJob | None:
    return (db.session.query(ProvisioningJob).filter_by(farm_id=farm_id, kind=kind)
            .order_by(ProvisioningJob.created_at.desc()).first())
