"""Environnement de la plateforme Ekylibre (APP_ENVIRONMENT) : recette ou production.

Une seule variable, vérifiée au démarrage (conception du staging, C-6) :

- absente ou vide : installation libre (développement, auto-hébergement), rien ne change ;
- ``staging`` : recette des clients en test ; bandeau « Recette » dans l'application et expéditeur
  obligatoirement en ``@ekylibre-dev.com`` ;
- ``production`` : production hébergée ; un expéditeur en ``@ekylibre-dev.com`` est refusé.

Toute autre valeur arrête l'application : une faute de frappe ne doit pas faire tourner une recette
comme une production, ni l'inverse.

En recette, ``ZAMMAD_HELP_URL`` (formulaire Zammad ou ``mailto:`` du support de recette) donne le lien
d'aide du bandeau et de la page de connexion (S9) ; une autre forme qu'``https:`` ou ``mailto:`` est
ignorée.

En recette encore, ``BILLING_SUPPORT_URL`` et ``BILLING_SUPPORT_API_KEY`` ouvrent le formulaire d'aide du
bandeau : la demande devient un ticket Zammad par billing (``app/api/support.py``) ; ``help_url`` reste le
repli si billing ou Zammad sont indisponibles.
"""

from __future__ import annotations

import os
import re
from email.utils import parseaddr
from urllib.parse import urlparse

KNOWN = ("staging", "production")
STAGING_DOMAIN = "ekylibre-dev.com"
# Realm Keycloak de chaque environnement (lot L4, C-7) : un jeton ou une connexion de production ne vaut
# jamais en recette, et l'inverse.
PLATFORM_REALMS = {"staging": "ekylibre-dev", "production": "ekylibre-farm"}


MAILTO = re.compile(r"^mailto:[^\s@<>\"]+@[^\s@<>\"]+$", re.IGNORECASE)


def help_url(value: str | None) -> str | None:
    """Lien d'aide de la recette, ou None s'il est absent ou d'une forme refusée."""
    url = (value or "").strip()
    if MAILTO.match(url):
        return url
    parsed = urlparse(url)
    return url if parsed.scheme == "https" and parsed.netloc else None


def support_url(value: str | None) -> str | None:
    """Adresse de billing pour les tickets d'aide (``http(s)://hôte``), ou None."""
    url = (value or "").strip().rstrip("/")
    parsed = urlparse(url)
    return url if parsed.scheme in ("http", "https") and parsed.netloc else None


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


def check_issuer(environment: str, issuer: str) -> None:
    """``OIDC_ISSUER`` doit viser le realm de l'environnement (``…/realms/ekylibre-dev`` en recette)."""
    if not issuer or not environment:
        return
    realm = PLATFORM_REALMS[environment]
    if not issuer.rstrip("/").endswith(f"/realms/{realm}"):
        raise EnvironmentMismatch(f"OIDC_ISSUER doit viser le realm {realm} quand APP_ENVIRONMENT={environment}.")


def register(app) -> None:
    """Fixe ``APP_ENVIRONMENT`` dans la configuration, ou empêche le démarrage."""
    env = check(os.environ.get("APP_ENVIRONMENT", ""), app.config.get("MAIL_DEFAULT_SENDER", ""))
    check_issuer(env, os.environ.get("OIDC_ISSUER", "").strip())
    app.config["APP_ENVIRONMENT"] = env
    staging = env == "staging"
    app.config["STAGING_HELP_URL"] = help_url(os.environ.get("ZAMMAD_HELP_URL")) if staging else None
    app.config["BILLING_SUPPORT_URL"] = support_url(os.environ.get("BILLING_SUPPORT_URL")) if staging else None
    app.config["BILLING_SUPPORT_API_KEY"] = (os.environ.get("BILLING_SUPPORT_API_KEY") or "").strip() if staging else ""


def support_form(app) -> bool:
    """Formulaire d'aide de la recette disponible : recette, billing et sa clé configurés."""
    return (app.config.get("APP_ENVIRONMENT") == "staging" and bool(app.config.get("BILLING_SUPPORT_URL"))
            and bool(app.config.get("BILLING_SUPPORT_API_KEY")))


def session_info(app) -> dict | None:
    """``environment`` de la session : ``{"name": "staging"}`` en recette (avec ``help_url`` s'il est
    configuré et ``support: "form"`` si le formulaire d'aide l'est), None sinon."""
    env = app.config.get("APP_ENVIRONMENT", "")
    if env != "staging":
        return None
    help = app.config.get("STAGING_HELP_URL")
    return {"name": env, **({"help_url": help} if help else {}), **({"support": "form"} if support_form(app) else {})}
