"""Connexion par le compte Ekylibre (Keycloak de la plateforme ; lot L4.1, doc/provisioning.md).

Un seul émetteur, ``OIDC_ISSUER``, sert à la connexion et au provisioning (``app/provisioning/token.py``) ;
son realm suit ``APP_ENVIRONMENT`` (``app/environment.py``). La connexion s'ouvre quand le secret du client
``lyvre`` (``OIDC_CLIENT_SECRET``) est aussi fourni. Code d'autorisation avec PKCE (S256) par Authlib, qui
vérifie l'ID token (signature, émetteur, audience, nonce).

- Seuls les membres du groupe Keycloak ``app:lyvre`` (posé par billing à la souscription), à l'e-mail
  vérifié, entrent ; sinon la connexion échoue sans créer de compte.
- Le compte Lyvre est retrouvé par ``(issuer, sub)`` (``oidc_identities``). Première connexion : compte
  créé, ou compte existant de même e-mail relié (e-mail vérifié par Keycloak), sauf un administrateur
  global : les comptes locaux d'administration ne s'ouvrent jamais par Keycloak.
- ``PASSWORD_LOGIN=admin`` : la connexion par mot de passe est réservée aux administrateurs globaux
  (l'administration de l'instance de Lyvre) ; les clients passent par leur compte Ekylibre.
"""
from __future__ import annotations

import os
import secrets
from datetime import datetime
from urllib.parse import quote

from flask import Blueprint, current_app, redirect, request, session
from flask_login import login_user
from sqlalchemy import func

from app.extensions import db
from app.models import User
from app.models.provisioning import OidcIdentity

GROUP = "app:lyvre"
bp = Blueprint("oidc", __name__, url_prefix="/auth/oidc")


class LoginRefused(Exception):
    pass


def issuer() -> str | None:
    return (os.environ.get("OIDC_ISSUER") or "").strip().rstrip("/") or None


def enabled() -> bool:
    return bool(issuer() and (os.environ.get("OIDC_CLIENT_SECRET") or "").strip())


def password_login_admin_only() -> bool:
    return (os.environ.get("PASSWORD_LOGIN") or "all").strip().lower() == "admin"


def session_info() -> dict | None:
    """Pour la page de connexion : bouton « compte Ekylibre », mot de passe réservé à l'administration."""
    if not enabled():
        return None
    return {"login_url": "/auth/oidc/login", "password_admin_only": password_login_admin_only()}


_client: dict = {"oauth": None}


def _oauth():
    if _client["oauth"] is None:
        from authlib.integrations.flask_client import OAuth

        oauth = OAuth(current_app._get_current_object())
        oauth.register(
            "ekylibre",
            client_id=(os.environ.get("OIDC_CLIENT_ID") or "lyvre").strip(),
            client_secret=os.environ["OIDC_CLIENT_SECRET"].strip(),
            server_metadata_url=f"{issuer()}/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"},
        )
        _client["oauth"] = oauth
    return _client["oauth"].ekylibre


def _redirect_uri() -> str:
    base = (current_app.config.get("APP_BASE_URL") or request.host_url).rstrip("/")
    return f"{base}/auth/oidc/callback"


def _exchange() -> dict:
    token = _oauth().authorize_access_token()
    return dict(token.get("userinfo") or {})


# Échange du code (remplaçable par les tests).
deps: dict = {"exchange": _exchange}


def safe_next(value: str | None) -> str:
    value = value or "/"
    return value if value.startswith("/") and not value.startswith("//") and "\\" not in value else "/"


def user_for(claims: dict, iss: str) -> User:
    """Utilisateur des claims (déjà vérifiés) ; lève LoginRefused."""
    groups = [str(g).lstrip("/") for g in (claims.get("groups") or []) if g]
    if GROUP not in groups:
        raise LoginRefused("Votre compte Ekylibre n'a pas d'accès à Lyvre.")
    sub = str(claims.get("sub") or "")
    email = str(claims.get("email") or "").strip().lower()
    if not sub or not email or claims.get("email_verified") is not True:
        raise LoginRefused("Adresse e-mail du compte Ekylibre non vérifiée.")
    identity = db.session.query(OidcIdentity).filter_by(issuer=iss, sub=sub).first()
    if identity is not None:
        user = identity.user
    else:
        user = db.session.query(User).filter(func.lower(User.email) == email).first()
        if user is not None and (user.is_admin or
                                 db.session.query(OidcIdentity).filter_by(user_id=user.id, issuer=iss).first()):
            raise LoginRefused("Ce compte Lyvre ne peut pas être ouvert par un compte Ekylibre.")
        if user is None:
            name = str(claims.get("name") or "").strip() or email.split("@")[0]
            user = User(email=email, full_name=name[:200], is_admin=False, is_active=True)
            user.set_password(secrets.token_urlsafe(32))
            db.session.add(user)
            db.session.flush()
        identity = OidcIdentity(user_id=user.id, issuer=iss, sub=sub)
        db.session.add(identity)
    if not user.is_active:
        raise LoginRefused("Compte Lyvre désactivé.")
    identity.last_login_at = user.last_login_at = datetime.utcnow()
    user.must_change_password = False
    db.session.commit()
    return user


def _login_error(message: str):
    return redirect(f"/login?sso_error={quote(message)}")


@bp.route("/login")
def login():
    if not enabled():
        return _login_error("Connexion par le compte Ekylibre indisponible.")
    session["oidc_next"] = safe_next(request.args.get("next"))
    return _oauth().authorize_redirect(_redirect_uri())


@bp.route("/callback")
def callback():
    if not enabled():
        return _login_error("Connexion par le compte Ekylibre indisponible.")
    try:
        user = user_for(deps["exchange"](), issuer())
    except LoginRefused as refused:
        db.session.rollback()
        return _login_error(str(refused))
    except Exception as error:  # noqa: BLE001 — état, code ou jeton refusés par Authlib
        current_app.logger.warning("[oidc] échec de la connexion : %s", error)
        db.session.rollback()
        return _login_error("Connexion par le compte Ekylibre échouée : réessayez.")
    login_user(user)
    session["auth_via"] = "oidc"
    from app.access import accessible_instances
    instances = accessible_instances(user)
    if len(instances) == 1:
        session["instance_id"] = instances[0].id
    return redirect(safe_next(session.pop("oidc_next", "/")))


def register(app) -> None:
    from app.extensions import csrf
    csrf.exempt(bp)
    app.register_blueprint(bp)
    app.jinja_env.globals["oidc_session_info"] = session_info   # page de connexion (app/templates/spa.html)
