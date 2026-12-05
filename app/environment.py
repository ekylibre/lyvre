"""Environnement de la plateforme Ekylibre (APP_ENVIRONMENT) : recette ou production.

Une seule variable, vérifiée au démarrage (conception du staging, C-6) :

- absente ou vide : installation libre (développement, auto-hébergement), rien ne change ;
- ``staging`` : recette des clients en test ; bandeau « Recette » dans l'application et expéditeur
  obligatoirement en ``@ekylibre-dev.com`` ;
- ``production`` : production hébergée ; un expéditeur en ``@ekylibre-dev.com`` est refusé.

Toute autre valeur arrête l'application : une faute de frappe ne doit pas faire tourner une recette
comme une production, ni l'inverse.
"""

from __future__ import annotations

import os
from email.utils import parseaddr

KNOWN = ("staging", "production")
STAGING_DOMAIN = "ekylibre-dev.com"


class EnvironmentMismatch(RuntimeError):
    """Configuration incohérente avec APP_ENVIRONMENT : l'application ne démarre pas."""


def _sender_domain(sender: str) -> str:
    address = parseaddr(sender or "")[1]
    return address.rpartition("@")[2].lower()


def check(environment: str, sender: str) -> str:
    """Valide APP_ENVIRONMENT et l'expéditeur par défaut ; renvoie l'environnement normalisé ("" si libre)."""
    env = (environment or "").strip().lower()
    if not env:
        return ""
    if env not in KNOWN:
        raise EnvironmentMismatch(
            f"APP_ENVIRONMENT={environment!r} inconnu : valeurs admises {', '.join(KNOWN)} (ou vide)."
        )
    domain = _sender_domain(sender)
    if env == "staging" and sender and domain != STAGING_DOMAIN:
        raise EnvironmentMismatch(f"Recette : MAIL_DEFAULT_SENDER doit être une adresse @{STAGING_DOMAIN}.")
    if env == "production" and domain == STAGING_DOMAIN:
        raise EnvironmentMismatch(f"Production : MAIL_DEFAULT_SENDER ne peut pas être une adresse @{STAGING_DOMAIN}.")
    return env


def register(app) -> None:
    """Fixe ``APP_ENVIRONMENT`` dans la configuration, ou empêche le démarrage."""
    app.config["APP_ENVIRONMENT"] = check(
        os.environ.get("APP_ENVIRONMENT", ""), app.config.get("MAIL_DEFAULT_SENDER", "")
    )


def session_info(app) -> dict | None:
    """``environment`` de la session : ``{"name": "staging"}`` en recette, None sinon."""
    env = app.config.get("APP_ENVIRONMENT", "")
    return {"name": env} if env == "staging" else None
