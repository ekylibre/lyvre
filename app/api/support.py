"""Formulaire d'aide : la demande devient un ticket Zammad, créé par billing.

``POST /api/v1/support/tickets`` (recette ou production, dès que billing est configuré,
``app/environment.py``) : le navigateur ne fournit que
l'objet, le message, l'adresse de la page et la clé d'idempotence ``request_id`` ; l'identité Keycloak
(``issuer``, ``sub``), la ferme (``farm_id``), l'application et l'adresse de l'instance sont ajoutées ici, par
le serveur, à partir de la session. Billing vérifie que le compte est membre de la ferme.

Billing : ``POST {BILLING_SUPPORT_URL}/internal/support/farms/{farm_id}/tickets``, en-tête
``X-Billing-Support-Key``. Billing choisit son mode (test ou live) au préfixe de cette clé, vérifié contre
``APP_ENVIRONMENT`` au démarrage : la demande ne porte pas d'autre champ d'environnement. Ni la clé ni le
message ne sont journalisés.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

import requests
from flask import current_app, g, jsonify, request
from flask_login import current_user

from app import environment, oidc
from app.extensions import db
from app.models.provisioning import OidcIdentity

from . import ApiError, bp, invalid, json_body

APP = "lyvre"
TIMEOUT = 10
SUBJECT_MAX = 150
MESSAGE_MAX = 5000
PAGE_URL_MAX = 2000
USER_AGENT_MAX = 500
UUID4 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


def _post(url: str, key: str, payload: dict) -> requests.Response:
    return requests.post(url, json=payload, headers={"X-Billing-Support-Key": key}, timeout=TIMEOUT)


# Appel de billing (remplaçable par les tests).
deps: dict = {"post": _post}


def _fallback() -> dict:
    """Lien d'aide de repli (``ZAMMAD_HELP_URL``), joint aux erreurs qui empêchent le formulaire."""
    help_url = current_app.config.get("HELP_URL")
    return {"help_url": help_url} if help_url else {}


def _unavailable(message: str = "Le support est momentanément indisponible.") -> ApiError:
    return ApiError("support_unavailable", message, status=503, extra=_fallback())


def _text(data: dict, field: str, label: str, maximum: int) -> str:
    value = data.get(field)
    value = value.strip() if isinstance(value, str) else ""
    if not value:
        raise invalid(f"{label} : obligatoire.", field)
    if len(value) > maximum:
        raise invalid(f"{label} : {maximum} caractères au plus.", field)
    return value


def _validated(data: dict) -> dict:
    payload = {"subject": _text(data, "subject", "Objet", SUBJECT_MAX),
               "message": _text(data, "message", "Message", MESSAGE_MAX)}
    request_id = data.get("request_id")
    if not isinstance(request_id, str) or not UUID4.match(request_id.strip().lower()):
        raise invalid("request_id : UUID v4 attendu.", "request_id")
    payload["request_id"] = request_id.strip().lower()
    page_url = data.get("page_url")
    if page_url not in (None, ""):
        parsed = urlparse(page_url) if isinstance(page_url, str) else None
        if parsed is None or parsed.scheme not in ("http", "https") or not parsed.netloc or len(page_url) > PAGE_URL_MAX:
            raise invalid("Adresse de la page invalide.", "page_url")
        payload["page_url"] = page_url
    return payload


def _identity() -> OidcIdentity | None:
    """Identité Keycloak de l'utilisateur connecté pour l'émetteur de l'environnement."""
    iss = oidc.issuer()
    if not iss:
        return None
    return db.session.query(OidcIdentity).filter_by(user_id=current_user.id, issuer=iss).first()


@bp.route("/support/tickets", methods=["POST"])
def support_ticket_create():
    if not environment.support_form(current_app):
        if not current_app.config.get("HELP_URL"):   # installation autonome sans aide : rien n'existe
            raise ApiError("not_found", "Ressource introuvable.", status=404)
        raise _unavailable("Le formulaire d'aide n'est pas configuré.")
    payload = _validated(json_body())

    account = getattr(g.current_instance, "provisioning", None)
    identity = _identity()
    if account is None or identity is None:
        raise ApiError("support_forbidden", "Le formulaire d'aide est réservé aux comptes Ekylibre sur une "
                       "instance de la plateforme.", status=403, extra=_fallback())

    from app.provisioning.accounts import instance_url
    payload.update(issuer=identity.issuer, sub=identity.sub, app=APP, instance_url=instance_url(account.farm_id))
    user_agent = (request.headers.get("User-Agent") or "").strip()
    if user_agent:
        payload["user_agent"] = user_agent[:USER_AGENT_MAX]

    url = f"{current_app.config['BILLING_SUPPORT_URL']}/internal/support/farms/{account.farm_id}/tickets"
    try:
        response = deps["post"](url, current_app.config["BILLING_SUPPORT_API_KEY"], payload)
    except requests.RequestException as error:
        current_app.logger.warning("[support] billing injoignable (ferme %s) : %s", account.farm_id,
                                   type(error).__name__)
        raise _unavailable() from None

    status = response.status_code
    if status == 201:
        try:
            ticket_number = str(response.json()["ticket_number"])
        except (ValueError, KeyError, TypeError):
            current_app.logger.warning("[support] réponse de billing illisible (ferme %s)", account.farm_id)
            raise _unavailable() from None
        return jsonify(ticket_number=ticket_number), 201
    current_app.logger.warning("[support] billing a refusé le ticket (ferme %s) : HTTP %s", account.farm_id, status)
    if status in (403, 404):
        raise ApiError("support_forbidden", "Votre compte n'est pas rattaché à cette ferme pour le support.",
                       status=403, extra=_fallback())
    if status == 409:
        raise ApiError("support_not_ready", "Le support de cette ferme n'est pas encore prêt : réessayez dans "
                       "quelques minutes.", status=409, extra=_fallback())
    if status == 422:
        raise invalid("Demande refusée par le support : vérifiez l'objet et le message.")
    if status == 429:
        raise ApiError("too_many_requests", "Trop de demandes envoyées : réessayez plus tard.", status=429,
                       extra=_fallback())
    # 401 (clé refusée : configuration), 5xx, réponse inattendue.
    raise _unavailable()
