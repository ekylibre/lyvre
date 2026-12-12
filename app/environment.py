"""Environnement de la plateforme Ekylibre (APP_ENVIRONMENT) : recette ou production.

Une seule variable, vérifiée au démarrage (conception du staging, C-6) :

- absente ou vide : installation libre (développement, auto-hébergement), rien ne change ;
- ``staging`` : recette des clients en test ; bandeau « Recette » dans l'application et expéditeur
  obligatoirement en ``@ekylibre-dev.com`` ;
- ``production`` : production hébergée ; un expéditeur en ``@ekylibre-dev.com`` est refusé.

Toute autre valeur arrête l'application : une faute de frappe ne doit pas faire tourner une recette
comme une production, ni l'inverse.

Aide (recette et production, partout où elle est configurée ; rien sans réglage) :

- ``ZAMMAD_HELP_URL`` (formulaire Zammad ou ``mailto:`` du support) donne le lien d'aide de l'application
  et de la page de connexion (S9) ; une autre forme qu'``https:`` ou ``mailto:`` est ignorée ;
- ``BILLING_SUPPORT_URL`` et ``BILLING_SUPPORT_API_KEY`` ouvrent le formulaire d'aide identifié : la demande
  devient un ticket Zammad par billing (``app/api/support.py``) ; ``help_url`` reste le repli si billing ou
  Zammad sont indisponibles. Billing choisit son mode (test ou live) au préfixe de la clé (``sk_test_``,
  ``sk_live_``) : une clé de l'autre mode que l'environnement empêche le démarrage.

Accès des collaborateurs (plateforme Ekylibre) : ``BILLING_ACCESS_API_KEY`` (``ak_test_`` en recette,
``ak_live_`` en production, même contrôle) fait passer « Donner un accès » par billing
(``app/services/billing_access.py``), à la même adresse ``BILLING_SUPPORT_URL``.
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
# Mode de billing de chaque environnement, lu au préfixe de la clé du formulaire d'aide.
SUPPORT_KEY_PREFIXES = {"staging": "sk_test_", "production": "sk_live_"}
# Idem pour la clé des accès des collaborateurs.
ACCESS_KEY_PREFIXES = {"staging": "ak_test_", "production": "ak_live_"}


MAILTO = re.compile(r"^mailto:[^\s@<>\"]+@[^\s@<>\"]+$", re.IGNORECASE)


def help_url(value: str | None) -> str | None:
    """Lien d'aide, ou None s'il est absent ou d'une forme refusée."""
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


def check_support_key(environment: str, key: str, *, prefixes: dict | None = None,
                      name: str = "BILLING_SUPPORT_API_KEY") -> None:
    """La clé doit désigner le mode de billing de l'environnement : une clé ``sk_live_`` en recette (ou
    ``sk_test_`` en production) déposerait les tickets dans l'autre mode ; de même pour ``ak_``."""
    if not key or not environment:
        return
    prefixes = prefixes or SUPPORT_KEY_PREFIXES
    expected = prefixes[environment]
    other = next(p for e, p in prefixes.items() if e != environment)
    if key.startswith(other):
        raise EnvironmentMismatch(f"{name} doit commencer par {expected} quand "
                                  f"APP_ENVIRONMENT={environment}.")


def register(app) -> None:
    """Fixe ``APP_ENVIRONMENT`` et l'aide dans la configuration, ou empêche le démarrage."""
    env = check(os.environ.get("APP_ENVIRONMENT", ""), app.config.get("MAIL_DEFAULT_SENDER", ""))
    check_issuer(env, os.environ.get("OIDC_ISSUER", "").strip())
    key = (os.environ.get("BILLING_SUPPORT_API_KEY") or "").strip()
    check_support_key(env, key)
    app.config["APP_ENVIRONMENT"] = env
    app.config["HELP_URL"] = help_url(os.environ.get("ZAMMAD_HELP_URL"))
    app.config["BILLING_SUPPORT_URL"] = support_url(os.environ.get("BILLING_SUPPORT_URL"))
    app.config["BILLING_SUPPORT_API_KEY"] = key
    access_key = (os.environ.get("BILLING_ACCESS_API_KEY") or "").strip()
    check_support_key(env, access_key, prefixes=ACCESS_KEY_PREFIXES, name="BILLING_ACCESS_API_KEY")
    app.config["BILLING_ACCESS_API_KEY"] = access_key


def support_form(app) -> bool:
    """Formulaire d'aide disponible : billing et sa clé configurés (recette ou production)."""
    return bool(app.config.get("BILLING_SUPPORT_URL")) and bool(app.config.get("BILLING_SUPPORT_API_KEY"))


def session_info(app) -> dict | None:
    """``environment`` de la session : ``name`` (``staging`` : bandeau « Recette » ; ``production`` ; None en
    installation libre), ``help_url`` si le lien d'aide est configuré, ``support: "form"`` si le formulaire
    d'aide l'est. None quand il n'y a ni environnement de la plateforme ni aide : rien ne s'affiche."""
    env = app.config.get("APP_ENVIRONMENT", "") or None
    help = app.config.get("HELP_URL")
    form = support_form(app)
    if env is None and not help and not form:
        return None
    return {"name": env, **({"help_url": help} if help else {}), **({"support": "form"} if form else {})}
