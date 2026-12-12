"""Favoris du menu (lot MN1, design_tableau_de_bord_parametrable.md § 6.3 et § 7).

Propres à l'utilisateur et à la structure : rangés dans `user_settings.nav_favorites` de la base de la structure
(règle de reconnaissance de `app.services.user_settings`). En démonstration (`LYVRE_DEMO`), le compte est partagé
entre visiteurs : les favoris vivent dans la session Flask du visiteur, jamais en base.
"""
from __future__ import annotations

from flask import current_app, g, session as flask_session
from flask_login import current_user

from app.extensions import db
from app.services import user_settings

MAX_FAVORITES = 30
DEMO_SESSION_KEY = "demo_nav_favorites"   # {str(instance_id): [clés]}


def _demo() -> bool:
    return bool(current_app.config.get("LYVRE_DEMO"))


def _clean(value, allowed: set[str] | None = None) -> list[str]:
    """Liste de clés sans doublon ni valeur étrangère, dans l'ordre, au plus MAX_FAVORITES."""
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for key in value:
        if isinstance(key, str) and key not in out and (allowed is None or key in allowed):
            out.append(key)
    return out[:MAX_FAVORITES]


def _read_current() -> list[str]:
    """Favoris dans la base ouverte pour la requête (route d'instance)."""
    return _clean(user_settings.read(user_settings.for_current_user(), "nav_favorites"))


def read(inst, allowed: set[str]) -> list[str]:
    """Favoris de l'utilisateur pour ``inst``, limités aux clés ``allowed`` (entrées visibles de son menu).

    La session (`GET /session`) est une route sans instance (app.tenant) : la base de la structure y est ouverte le
    temps de la lecture. Base illisible (migration pas encore passée…) : aucun favori, plutôt qu'une session en
    erreur."""
    if _demo():
        return _clean(flask_session.get(DEMO_SESSION_KEY, {}).get(str(inst.id)), allowed)
    if getattr(g, "tenant_engine", None) is not None and getattr(g, "current_instance", None) is inst:
        return _clean(_read_current(), allowed)
    from app.tenant import get_tenant_engine
    saved = g.get("current_instance"), g.get("tenant_engine")
    try:
        g.current_instance, g.tenant_engine = inst, get_tenant_engine(inst)
        return _clean(_read_current(), allowed)
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.warning("Instance %s : favoris du menu illisibles : %r", inst.slug, exc)
        return []
    finally:
        g.current_instance, g.tenant_engine = saved


def save(inst, keys: list[str]) -> list[str]:
    """Enregistre les favoris (déjà validés) de l'utilisateur pour la structure courante."""
    keys = _clean(keys)
    if _demo():
        stored = dict(flask_session.get(DEMO_SESSION_KEY, {}))
        stored[str(inst.id)] = keys
        flask_session[DEMO_SESSION_KEY] = stored
        return keys
    user_settings.save(current_user, nav_favorites=keys)
    return keys
