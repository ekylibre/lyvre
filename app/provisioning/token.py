"""Jeton de billing (contrat de provisioning v1, doc/provisioning.md).

Billing obtient de Keycloak un jeton *client credentials* : signé par le realm (JWKS), émis par
``OIDC_ISSUER``, audience ``lyvre``, client ``billing-provisioning`` (``azp``), portée
``provisioning:lyvre``. Sans ``OIDC_ISSUER``, le provisioning est fermé (404).
"""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass

import requests
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySet

SCOPE = "provisioning:lyvre"
JWKS_TTL = 300
JWKS_MIN_REFRESH = 60   # un jeton à clé inconnue ne relit pas le JWKS plus d'une fois par minute
ALGORITHMS = ["RS256", "RS384", "RS512", "PS256", "ES256"]


@dataclass(frozen=True)
class Config:
    issuer: str
    audience: str
    client: str
    jwks_url: str


def config() -> Config | None:
    issuer = (os.environ.get("OIDC_ISSUER") or "").strip().rstrip("/")
    if not issuer:
        return None
    return Config(
        issuer=issuer,
        audience=(os.environ.get("PROVISIONING_AUDIENCE") or "lyvre").strip(),
        client=(os.environ.get("PROVISIONING_CLIENT") or "billing-provisioning").strip(),
        jwks_url=(os.environ.get("OIDC_JWKS_URL") or f"{issuer}/protocol/openid-connect/certs").strip(),
    )


# Clés du realm (remplaçables par les tests) et cache.
deps: dict = {"keys": None}
_cache: dict = {"at": 0.0, "url": None, "keys": None}
_lock = threading.Lock()


def _keys(cfg: Config, refresh: bool = False):
    if deps["keys"] is not None:
        return deps["keys"]
    with _lock:
        age = time.monotonic() - _cache["at"]
        stale = _cache["url"] != cfg.jwks_url or age >= JWKS_TTL or (refresh and age >= JWKS_MIN_REFRESH)
        if stale:
            res = requests.get(cfg.jwks_url, timeout=10)
            res.raise_for_status()
            _cache.update(at=time.monotonic(), url=cfg.jwks_url, keys=KeySet.import_key_set(res.json()))
        return _cache["keys"]


class TokenRefused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def check(cfg: Config, header: str | None) -> dict:
    """Claims du jeton de billing ; lève TokenRefused (401 jeton absent ou invalide, 403 droits insuffisants)."""
    if not header or not header.startswith("Bearer "):
        raise TokenRefused(401, "Jeton de billing absent.")
    token = header[len("Bearer "):].strip()
    claims = None
    registry = jwt.JWTClaimsRegistry(leeway=30, iss={"essential": True, "value": cfg.issuer},
                                     aud={"essential": True, "value": cfg.audience}, exp={"essential": True})
    for refresh in (False, True):   # clé tournée : on relit le JWKS une fois
        try:
            claims = jwt.decode(token, _keys(cfg, refresh), algorithms=ALGORITHMS).claims
            break
        except (JoseError, ValueError, KeyError) as error:
            if refresh:
                raise TokenRefused(401, "Jeton invalide.") from error
        except requests.RequestException as error:
            raise TokenRefused(401, "Clés du realm injoignables.") from error
    try:
        registry.validate(claims)
    except JoseError as error:
        raise TokenRefused(401, "Jeton invalide.") from error
    if claims.get("azp") != cfg.client:
        raise TokenRefused(403, "Client non autorisé.")
    if SCOPE not in str(claims.get("scope") or "").split():
        raise TokenRefused(403, f"Portée {SCOPE} absente.")
    return dict(claims)
