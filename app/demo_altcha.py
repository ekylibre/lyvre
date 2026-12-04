"""ALTCHA sur la connexion de la démonstration (demo.lyvre.org).

Les identifiants de la démo sont publics (page de connexion) : la connexion par formulaire exige une
preuve de travail calculée par le navigateur à l'ouverture de la page, vérifiée ici avant la recherche
du compte. Rend coûteuse la connexion scriptée. Aucun service tiers : défi signé par HMAC (bibliothèque
MIT `altcha`), vérification locale.

Actif seulement en démonstration (`LYVRE_DEMO=1`) avec un secret `LYVRE_DEMO_ALTCHA_SECRET` d'au moins
32 caractères. Réglages communs avec Fourmy (mesures du 04/12/2026) : PBKDF2/SHA-256, coût
`LYVRE_DEMO_ALTCHA_COST` (1 000), compteur aléatoire 1 000–2 000, soit ≈ 1,5 M itérations
(≈ 0,15 s sur un poste, ≈ 1 s sur un téléphone modeste). Défi valable 20 minutes.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from collections import OrderedDict

from altcha import create_challenge, verify_solution

from app import demo

ALGORITHM = "PBKDF2/SHA-256"
COUNTER_MIN = 1_000
COUNTER_MAX = 2_000
DEFAULT_COST = 1_000
TTL_SECONDS = 20 * 60
REGISTRY_MAX = 10_000      # au-delà, les défis les plus anciens sortent du registre (ils ont presque expiré)
MAX_PAYLOAD = 8_192

# Clients de l'API dans le processus (scripts/demo_seed.py, app/services/demo_load.py) : ils se connectent
# comme le visiteur sans navigateur. Clé de l'environnement WSGI posée par le client de test, qu'une requête HTTP
# ne peut pas fournir (les en-têtes y arrivent en HTTP_*).
INTERNAL_CLIENT = "lyvre.demo_internal_client"

MESSAGES = {
    "missing": "Preuve anti-robot absente.",
    "invalid": "Preuve anti-robot invalide.",
    "expired": "Preuve anti-robot expirée.",
    "replayed": "Preuve anti-robot déjà utilisée.",
}


def _secret() -> str:
    return os.environ.get("LYVRE_DEMO_ALTCHA_SECRET", "")


def enabled() -> bool:
    return demo.enabled() and len(_secret()) >= 32


def _cost() -> int:
    try:
        value = int(os.environ.get("LYVRE_DEMO_ALTCHA_COST", ""))
    except ValueError:
        return DEFAULT_COST
    return value if value > 0 else DEFAULT_COST


def _keys() -> tuple[str, str]:
    """Deux clés tirées d'un seul secret (mêmes libellés que Fourmy) : signature du défi, signature de la
    clé dérivée (mode déterministe, vérification sans refaire le calcul)."""
    secret = _secret().encode()

    def derive(label: str) -> str:
        digest = hmac.new(secret, label.encode(), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()

    return derive("altcha-challenge"), derive("altcha-key")


def challenge(now: float | None = None) -> dict:
    """Nouveau défi signé, au format JSON attendu par le widget."""
    signature_key, key_signature_key = _keys()
    expires = int((now if now is not None else time.time()) + TTL_SECONDS)
    created = create_challenge(
        algorithm=ALGORITHM,
        cost=_cost(),
        counter=COUNTER_MIN + secrets.randbelow(COUNTER_MAX - COUNTER_MIN + 1),
        expires_at=expires,
        hmac_secret=signature_key,
        hmac_key_secret=key_signature_key,
    )
    return created.to_dict()


class _Registry:
    """Signatures des défis déjà servis, avec leur expiration. En mémoire du processus : valable tant que
    la démo tourne dans un seul processus (gunicorn -w 1, une réplique) ; plusieurs processus
    demanderaient un registre partagé."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._used: OrderedDict[str, float] = OrderedDict()

    def remember(self, signature: str, expires_at: float, now: float) -> bool:
        with self._lock:
            for sig in [s for s, exp in self._used.items() if exp <= now]:
                del self._used[sig]
            if signature in self._used:
                return False
            while len(self._used) >= REGISTRY_MAX:
                self._used.popitem(last=False)
            self._used[signature] = expires_at
            return True

    def clear(self) -> None:
        with self._lock:
            self._used.clear()


_registry = _Registry()


def internal_client(app):
    """Client de test de l'application dispensé de la preuve à la connexion (chargements de la démo)."""
    client = app.test_client()
    client.environ_base[INTERNAL_CLIENT] = True
    return client


def required(environ) -> bool:
    """Preuve exigée pour cette connexion : démonstration avec secret, hors client interne."""
    return enabled() and environ.get(INTERNAL_CLIENT) is not True


def reset_registry() -> None:
    """Pour les tests."""
    _registry.clear()


def verify(payload: str | None, now: float | None = None) -> str:
    """Charge utile du widget (base64 de `{challenge, solution}`) : "ok", "missing", "invalid", "expired"
    ou "replayed". Une preuve acceptée est inscrite au registre (usage unique)."""
    if not payload:
        return "missing"
    if not isinstance(payload, str) or len(payload) > MAX_PAYLOAD:
        return "invalid"
    signature_key, key_signature_key = _keys()
    try:
        result = verify_solution(payload, signature_key, hmac_key_secret=key_signature_key)
    except Exception:   # charge utile hostile : jamais d'erreur 500
        return "invalid"
    if result.expired:
        return "expired"
    if not result.verified:
        return "invalid"
    try:
        parsed = json.loads(base64.b64decode(payload))["challenge"]
        signature = parsed["signature"]
        expires_at = float(parsed["parameters"].get("expiresAt") or 0)
    except (ValueError, KeyError, TypeError):
        return "invalid"
    current = now if now is not None else time.time()
    return "ok" if _registry.remember(signature, expires_at or current + TTL_SECONDS, current) else "replayed"
