"""Démo unifiée GAEC JOULIN (lot W4.4) : rechargement par l'orchestration de ekylibre/demo-data.

- `POST /api/v1/demo/reload {ref?}` : lance `flask demo load` dans un sous-processus (la base visée n'est pas
  l'instance de la requête) et répond 202 ; 409 si un chargement tourne déjà ;
- `GET /api/v1/demo/status` : état du dernier chargement (`demo-load.json`) et version chargée.

Jeton `Authorization: Bearer <LYVRE_DEMO_ADMIN_TOKEN>` (32 caractères au moins) ; hors démonstration, ou sans
jeton configuré, les deux routes répondent 404. Sans session : CSRF sans objet.
"""
from __future__ import annotations

import hmac
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

from flask import current_app, jsonify, request

from app.extensions import csrf

from . import ApiError, bp, json_body

MIN_TOKEN = 32
RUNNING_TIMEOUT = timedelta(minutes=20)   # au-delà, un état « running » est celui d'un processus disparu


def _guard() -> None:
    token = (os.environ.get("LYVRE_DEMO_ADMIN_TOKEN") or "").strip()
    if not current_app.config.get("LYVRE_DEMO") or len(token) < MIN_TOKEN:
        raise ApiError("not_found", "Ressource introuvable.", 404)
    given = request.headers.get("Authorization", "")
    given = given[len("Bearer "):].strip() if given.startswith("Bearer ") else ""
    if not hmac.compare_digest(given.encode(), token.encode()):
        raise ApiError("unauthenticated", "Jeton d'administration de la démo invalide.", 401)


def _running(state: dict) -> bool:
    if state.get("state") != "running" or not state.get("started_at"):
        return False
    try:
        started = datetime.fromisoformat(state["started_at"])
    except ValueError:
        return False
    return datetime.now(timezone.utc) - started < RUNNING_TIMEOUT


@bp.route("/demo/reload", methods=["POST"])
@csrf.exempt
def demo_reload():
    _guard()
    from app.services import demo_load

    ref = str((json_body() if request.data else {}).get("ref") or "latest").strip()
    if not demo_load.TAG.match(ref):
        raise ApiError("validation_error", "Étiquette invalide.", 422, fields={"ref": "Étiquette invalide."})
    if _running(demo_load.read_state()):
        raise ApiError("conflict", "Un chargement de la démo est déjà en cours.", 409)
    demo_load.write_state(state="running", ref=ref, started_at=demo_load.now_iso(), finished_at=None, error=None)
    subprocess.Popen([sys.executable, "-m", "flask", "demo", "load", "--ref", ref], cwd=current_app.root_path + "/..",
                     stdout=sys.stdout, stderr=sys.stderr, start_new_session=True)
    return jsonify(state="running", ref=ref), 202


@bp.route("/demo/status")
def demo_status():
    _guard()
    from app.services import demo_load

    state = demo_load.read_state()
    if state.get("state") == "running" and not _running(state):
        state["state"] = "failed"
        state["error"] = state.get("error") or "Chargement interrompu."
    return jsonify(**state, loaded=demo_load.read_version())
