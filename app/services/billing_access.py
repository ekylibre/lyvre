"""Accès des collaborateurs sur la plateforme Ekylibre : « Donner un accès » passe par billing (F5).

Sur une instance créée par billing (``ProvisioningAccount``), quand ``BILLING_SUPPORT_URL`` et
``BILLING_ACCESS_API_KEY`` sont réglés, ``instance_access.add_member`` appelle billing **avant** de
créer le membre local : billing retrouve l'identité Ekylibre de l'adresse, ou la crée et l'invite,
puis lui ouvre Lyvre (groupe ``app:lyvre``). Le retrait se fait d'abord ici (l'accès est coupé tout
de suite), puis billing est prévenu au mieux ; son rapprochement horaire rattrape un appel perdu.

Billing : ``POST|DELETE {BILLING_SUPPORT_URL}/internal/access/farms/{farm_id}/grants``, en-tête
``X-Billing-Access-Key`` (préfixe ``ak_test_`` ou ``ak_live_``, qui choisit le mode de billing ;
vérifié contre ``APP_ENVIRONMENT`` au démarrage). Ni la clé ni l'adresse ne sont journalisées.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

import requests
from flask import current_app

APP = "lyvre"
TIMEOUT = 10


class BillingAccessError(Exception):
    """Refus ou panne de billing : ``status`` HTTP (0 : injoignable) et ``code`` de billing."""

    def __init__(self, status: int, code: str | None = None):
        super().__init__(f"billing {status} {code or ''}".strip())
        self.status, self.code = status, code


@dataclass(frozen=True)
class Granted:
    identity: str            # "created" (compte Ekylibre créé et invité) | "existing"
    invitation_sent: bool


def _post(url: str, key: str, payload: dict) -> requests.Response:
    return requests.post(url, json=payload, headers={"X-Billing-Access-Key": key}, timeout=TIMEOUT)


def _delete(url: str, key: str, params: dict) -> requests.Response:
    return requests.delete(url, params=params, headers={"X-Billing-Access-Key": key}, timeout=TIMEOUT)


# Appels de billing (remplaçables par les tests).
deps: dict = {"post": _post, "delete": _delete}


def enabled(app=None) -> bool:
    cfg = (app or current_app).config
    return bool(cfg.get("BILLING_SUPPORT_URL")) and bool(cfg.get("BILLING_ACCESS_API_KEY"))


def _url(farm_id: str) -> str:
    return f"{current_app.config['BILLING_SUPPORT_URL']}/internal/access/farms/{farm_id}/grants"


def _code(response: requests.Response) -> str | None:
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        return None
    return detail if isinstance(detail, str) else None


def grant(farm_id: str, *, email: str, full_name: str | None, inviter_issuer: str, inviter_sub: str) -> Granted:
    """Donne l'accès à Lyvre ; lève ``BillingAccessError`` si billing refuse ou ne répond pas."""
    payload = {"app": APP, "email": email, "inviter": {"issuer": inviter_issuer, "sub": inviter_sub},
               "request_id": str(uuid.uuid4())}
    if full_name:
        payload["full_name"] = full_name
    try:
        response = deps["post"](_url(farm_id), current_app.config["BILLING_ACCESS_API_KEY"], payload)
    except requests.RequestException as error:
        current_app.logger.warning("[accès] billing injoignable (ferme %s) : %s", farm_id, type(error).__name__)
        raise BillingAccessError(0) from None
    if response.status_code in (200, 201):
        try:
            body = response.json()
            return Granted(identity=str(body["identity"]), invitation_sent=bool(body.get("invitation_sent")))
        except (ValueError, KeyError, TypeError):
            current_app.logger.warning("[accès] réponse de billing illisible (ferme %s)", farm_id)
            raise BillingAccessError(502) from None
    code = _code(response)
    current_app.logger.warning("[accès] billing a refusé l'accès (ferme %s) : HTTP %s %s", farm_id,
                               response.status_code, code or "")
    raise BillingAccessError(response.status_code, code)


def revoke(farm_id: str, *, email: str) -> bool:
    """Prévient billing du retrait, au mieux : ``False`` (journalisé) si billing ne l'a pas pris."""
    try:
        response = deps["delete"](_url(farm_id), current_app.config["BILLING_ACCESS_API_KEY"],
                                  {"app": APP, "email": email})
    except requests.RequestException as error:
        current_app.logger.warning("[accès] retrait non transmis à billing (ferme %s) : %s", farm_id,
                                   type(error).__name__)
        return False
    if response.status_code != 204:
        current_app.logger.warning("[accès] retrait refusé par billing (ferme %s) : HTTP %s", farm_id,
                                   response.status_code)
        return False
    return True
