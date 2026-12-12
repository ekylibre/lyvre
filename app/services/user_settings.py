"""Réglages de l'utilisateur courant pour la structure courante (table `user_settings`, lot TB1).

Règle de reconnaissance (design_tableau_de_bord_parametrable.md § 3.1) : après une restauration ou un transfert,
`user_id` peut désigner une autre personne (méta-bases distinctes). Une ligne n'est donc lue que si son courriel
correspond à l'utilisateur :

1. `user_id` et courriel correspondent → ligne utilisée ;
2. sinon, une ligne au même courriel (casse ignorée) → utilisée et réattachée au `user_id` courant ;
3. sinon → aucune ligne (défauts). Une ligne au même `user_id` mais à un autre courriel n'est **jamais** lue : elle
   est remplacée au premier enregistrement.
"""
from __future__ import annotations

import copy
import json
import logging
from datetime import datetime

from flask_login import current_user
from sqlalchemy import func

from app.extensions import db
from app.models import UserSettings

log = logging.getLogger(__name__)

JSON_FIELDS = {"dashboard": None, "nav_favorites": [], "calculator_inputs": {}}


def _email(user) -> str:
    return (user.email or "").strip().lower()


def find(user) -> UserSettings | None:
    """Ligne de l'utilisateur selon la règle de reconnaissance ; réattache une ligne reconnue au courriel."""
    if user is None or not getattr(user, "id", None):
        return None
    email = _email(user)
    row = db.session.query(UserSettings).filter_by(user_id=user.id).first()
    if row is not None and (row.user_email or "").strip().lower() == email:
        return row
    by_email = (db.session.query(UserSettings).filter(func.lower(UserSettings.user_email) == email)
                .order_by(UserSettings.updated_at.desc()).first())
    if by_email is None:
        return None
    if row is not None:
        # Le `user_id` est pris par une autre personne (autre plateforme) : sa ligne n'est plus lisible par personne.
        db.session.delete(row)
        db.session.flush()
    by_email.user_id = user.id
    db.session.commit()
    return by_email


def for_current_user() -> UserSettings | None:
    return find(current_user if current_user.is_authenticated else None)


def read(row: UserSettings | None, field: str):
    """Valeur JSON d'un champ ; illisible → valeur par défaut (avec un avertissement au journal)."""
    default = copy.deepcopy(JSON_FIELDS[field])           # jamais l'objet partagé : l'appelant peut le modifier
    raw = getattr(row, field) if row is not None else None
    if raw is None:
        return default
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        log.warning("user_settings %s illisible pour l'utilisateur %s : valeur par défaut", field, row.user_id)
        return default


def save(user, **fields) -> UserSettings:
    """Enregistre des champs (`dashboard`, `nav_favorites`, `calculator_inputs`) pour l'utilisateur ; `None` remet
    `dashboard` au défaut. Remplace une ligne au même `user_id` qui appartenait à une autre personne."""
    unknown = set(fields) - set(JSON_FIELDS)
    if unknown:
        raise ValueError(f"Champs inconnus : {', '.join(sorted(unknown))}")
    row = find(user)
    if row is None:
        stale = db.session.query(UserSettings).filter_by(user_id=user.id).first()
        if stale is not None:
            db.session.delete(stale)
            db.session.flush()
        row = UserSettings(user_id=user.id, user_email=_email(user))
        db.session.add(row)
    row.user_email = _email(user)
    for field, value in fields.items():
        setattr(row, field, None if value is None else json.dumps(value, ensure_ascii=False, separators=(",", ":")))
    row.updated_at = datetime.utcnow()
    db.session.commit()
    return row


def delete_for(user_id: int) -> None:
    """Retire les réglages d'un utilisateur dans la base ouverte (retrait d'accès à la structure)."""
    db.session.query(UserSettings).filter_by(user_id=user_id).delete()
    db.session.commit()
