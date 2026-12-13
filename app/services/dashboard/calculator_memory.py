"""Dernière simulation de chaque calculette (lot TB4, design_tableau_de_bord_parametrable.md § 5, CA-1).

On garde les **valeurs saisies**, pas le résultat : la cellule du tableau de bord recalcule, et suit donc les barèmes
datés et le décompte des échéances. Seule exception, les calculettes qui interrogent un service extérieur
(`REMOTE`, cartes de l'IGN) : la cellule montre les chiffres mémorisés au moment du calcul (`headline`).

Par utilisateur et par structure (`user_settings.calculator_inputs`, base de la structure) ; en démo, dans la session
Flask du visiteur. Plafond `MAX_BYTES` : les simulations les plus anciennes sont retirées.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime

from flask import current_app, g
from flask import session as flask_session
from flask_login import current_user

from app.services import user_settings

log = logging.getLogger(__name__)

DEMO_SESSION_KEY = "demo_calculator_inputs"
MAX_BYTES = 64 * 1024
MAX_VALUE = 300                       # caractères d'une valeur saisie (comme `calculators.parse`)


def _demo() -> bool:
    return bool(current_app.config.get("LYVRE_DEMO"))


def _instance_key() -> str | None:
    inst = getattr(g, "current_instance", None)
    return str(inst.id) if inst is not None else None


def all_inputs() -> dict:
    """Simulations mémorisées de l'utilisateur pour la structure courante : `{code: {values, at, headline?}}`."""
    key = _instance_key()
    if key is None:
        return {}
    if _demo():
        return dict(flask_session.get(DEMO_SESSION_KEY, {}).get(key, {}))
    stored = user_settings.read(user_settings.for_current_user(), "calculator_inputs")
    return dict(stored) if isinstance(stored, dict) else {}


def last(code: str) -> dict | None:
    entry = all_inputs().get(code)
    return entry if isinstance(entry, dict) and isinstance(entry.get("values"), dict) else None


def _trim(memory: dict) -> dict:
    """Retire les simulations les plus anciennes jusqu'à passer sous le plafond."""
    ordered = sorted(memory.items(), key=lambda item: str(item[1].get("at", "")))
    while ordered and len(json.dumps(dict(ordered), ensure_ascii=False).encode()) > MAX_BYTES:
        ordered.pop(0)
    return dict(ordered)


def remember(module, raw: dict, payload: dict) -> None:
    """Après un calcul réussi : mémorise les valeurs saisies (entrées connues de la calculette seulement) et, pour une
    calculette distante, les chiffres principaux. Sans structure ouverte, ou par clé d'API : rien. Une erreur
    d'enregistrement n'empêche pas de rendre le résultat."""
    key = _instance_key()
    if key is None or getattr(g, "api_key", None) is not None:
        return
    if not _demo() and not current_user.is_authenticated:
        return
    spec = module.SPEC
    values = {i.key: str(raw[i.key])[:MAX_VALUE] for i in spec.inputs if raw.get(i.key) not in (None, "")}
    entry = {"values": values, "at": datetime.now().isoformat(timespec="seconds")}
    if getattr(module, "REMOTE", False):
        entry["headline"] = payload["headline"][:2]
    try:
        memory = all_inputs()
        memory.pop(spec.code, None)                  # en dernier : à date égale, la plus récente est gardée
        memory[spec.code] = entry
        memory = _trim(memory)
        if _demo():
            stored = dict(flask_session.get(DEMO_SESSION_KEY, {}))
            stored[key] = memory
            flask_session[DEMO_SESSION_KEY] = stored
        else:
            user_settings.save(current_user, calculator_inputs=memory)
    except Exception:  # noqa: BLE001 — la mémorisation est un confort : le calcul reste rendu
        from app.extensions import db
        db.session.rollback()
        log.warning("Simulation de la calculette %s non mémorisée", spec.code, exc_info=True)
