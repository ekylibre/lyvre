"""Accès aux instances : membres, rôles et comptes créés à cette occasion (méta-base).

Seul porteur des règles d'accès, appelé par la page Accès (instance courante), la fiche instance
de l'administrateur global, la création et l'import d'une instance
(claudedocs/design_acces_instances.md §3) :

- un administrateur global (`users.is_admin`) a accès à tout, sans ligne d'accès : il ne s'ajoute
  ni ne se modifie ici ;
- une instance garde au moins un administrateur (hors administrateurs globaux) ;
- un compte créé ici reçoit un mot de passe initial et doit le changer à la première connexion
  (`must_change_password`) ;
- sur la plateforme Ekylibre (`PASSWORD_LOGIN=admin`, `app/oidc.py`), `add_member` ne demande pas de mot
  de passe : le compte est créé avec un mot de passe aléatoire que personne ne connaît, et la personne entre
  par son compte Ekylibre de même e-mail vérifié (`oidc.user_for` relie alors les deux comptes) ;
- sur une instance créée par billing, quand billing est configuré pour les accès
  (`app/services/billing_access.py`), `add_member` fait d'abord donner l'accès par billing (compte
  Ekylibre retrouvé, ou créé et invité, ouvert à Lyvre) et ne crée le membre qu'après son accord ;
  `remove_member` retire le membre ici puis prévient billing, au mieux.

`parse_grants` valide une liste de lignes sans rien écrire, pour qu'une création d'instance soit
refusée en entier avant le provisioning de sa base.
"""
import secrets
from dataclasses import dataclass

from sqlalchemy import func

from app.extensions import db
from app.models import InstanceMembership, User
from app.models.instance_membership import ROLE_ADMIN, ROLE_LABELS, ROLES

MIN_PASSWORD = 8


class AccessError(Exception):
    """Refus lisible ; `field` suit le chemin du formulaire (`members.1.password`)."""

    def __init__(self, message, field=None, status=422, code=None):
        super().__init__(message)
        self.message, self.field, self.status = message, field, status
        self.code = code or {403: "forbidden", 404: "not_found", 409: "conflict",
                             429: "too_many_requests"}.get(status, "validation_error")


@dataclass
class Grant:
    """Ligne validée : compte existant (`user`) ou nouveau compte (`email`, `password`)."""
    role: str
    user: User | None = None
    email: str | None = None
    full_name: str | None = None
    password: str | None = None


def role_options(instance=None) -> list[dict]:
    """Rôles proposés ; « Livreur » seulement si le module Livraisons est activé (lot L4)."""
    from app.models.instance_membership import ROLE_DELIVERY
    return [{"value": r, "label": ROLE_LABELS[r]} for r in ROLES
            if r != ROLE_DELIVERY or (instance is not None and instance.has_deliveries)]


def _user_by_email(email: str) -> User | None:
    return db.session.query(User).filter(func.lower(User.email) == email).first()


def _role(value, field="role") -> str:
    if value not in ROLES:
        raise AccessError("Rôle inconnu.", field)
    return value


def _email(value, field="email") -> str:
    email = str(value or "").strip().lower()
    if "@" not in email or len(email) > 200:
        raise AccessError("Email invalide.", field)
    return email


def _password(value, field="password") -> str:
    password = str(value or "")
    if len(password) < MIN_PASSWORD:
        raise AccessError(f"{MIN_PASSWORD} caractères au moins.", field)
    return password


def _full_name(value) -> str | None:
    return str(value or "").strip()[:200] or None


def _existing_user(value, field="user_id") -> User:
    user = db.session.get(User, value) if isinstance(value, int) and not isinstance(value, bool) else None
    if user is None:
        raise AccessError("Utilisateur introuvable.", field)
    if user.is_admin:
        raise AccessError("Administrateur global : il a déjà accès à toutes les instances.", field)
    return user


# ------------------------------------------------------------------ lignes à la création


def parse_grants(items, *, field="members") -> list[Grant]:
    """Valide toute la liste sans écrire ; lève AccessError sur la première ligne fautive."""
    if items in (None, ""):
        return []
    if not isinstance(items, list):
        raise AccessError("Utilisateurs attendus sous forme de liste.", field)
    grants, seen_ids, seen_emails = [], set(), set()
    for i, item in enumerate(items):
        path = f"{field}.{i}"
        if not isinstance(item, dict):
            raise AccessError("Ligne invalide.", path)
        role = _role(item.get("role"), f"{path}.role")
        if item.get("user_id") not in (None, ""):
            user = _existing_user(item.get("user_id"), f"{path}.user_id")
            if user.id in seen_ids:
                raise AccessError("Utilisateur déjà dans la liste.", f"{path}.user_id")
            seen_ids.add(user.id)
            seen_emails.add(user.email.lower())
            grants.append(Grant(role=role, user=user))
            continue
        email = _email(item.get("email"), f"{path}.email")
        if email in seen_emails:
            raise AccessError("Email déjà dans la liste.", f"{path}.email")
        if _user_by_email(email) is not None:
            raise AccessError("Un compte existe avec cet email : choisissez-le dans la liste.", f"{path}.email")
        seen_emails.add(email)
        grants.append(Grant(role=role, email=email, full_name=_full_name(item.get("full_name")),
                            password=_password(item.get("password"), f"{path}.password")))
    return grants


def grants_warnings(grants: list[Grant]) -> list[str]:
    """Avertissements non bloquants : aucun administrateur parmi les lignes, comptes désactivés."""
    warnings = []
    if grants and not any(g.role == ROLE_ADMIN for g in grants):
        warnings.append("Aucun administrateur parmi les utilisateurs : seuls les administrateurs globaux "
                        "pourront gérer les accès de l'instance.")
    for g in grants:
        if g.user is not None and not g.user.is_active:
            warnings.append(f"Compte {g.user.email} désactivé : l'accès prendra effet à sa réactivation.")
    return warnings


def create_user(email: str, full_name: str | None, password: str | None) -> User:
    """Nouveau compte (non administrateur) avec mot de passe initial à changer ; sans mot de passe
    (plateforme Ekylibre), un mot de passe aléatoire inutilisable et rien à changer."""
    user = User(email=email, full_name=full_name, is_active=True, must_change_password=password is not None)
    user.set_password(password if password is not None else secrets.token_urlsafe(32))
    db.session.add(user)
    db.session.flush()
    return user


def apply_grants(instance, grants: list[Grant], by_user) -> dict:
    """Crée les comptes et les accès des lignes validées ; flush, sans commit."""
    created = 0
    for g in grants:
        user = g.user
        if user is None:
            user = create_user(g.email, g.full_name, g.password)
            created += 1
        db.session.add(InstanceMembership(user_id=user.id, instance_id=instance.id, role=g.role,
                                          created_by_user_id=by_user.id if by_user else None))
    db.session.flush()
    return {"created": created, "granted": len(grants)}


def grants_summary(counts: dict) -> str:
    """« 1 compte créé, 2 accès donnés » (vide sans ligne)."""
    if not counts["granted"]:
        return ""
    parts = []
    if counts["created"]:
        parts.append(f"{counts['created']} compte{'s' if counts['created'] > 1 else ''} créé{'s' if counts['created'] > 1 else ''}")
    parts.append(f"{counts['granted']} accès donné{'s' if counts['granted'] > 1 else ''}")
    return ", ".join(parts)


# ------------------------------------------------------------------ membres d'une instance


def _member(user: User, membership: InstanceMembership | None, me_id) -> dict:
    role = ROLE_ADMIN if user.is_admin else membership.role
    return {"user_id": user.id, "email": user.email, "full_name": user.full_name, "role": role,
            "role_label": ROLE_LABELS[role], "global_admin": user.is_admin, "is_active": user.is_active,
            "is_me": user.id == me_id}


def members(instance, me_id=None) -> list[dict]:
    """Membres de l'instance, administrateurs globaux compris (non modifiables), par email."""
    memberships = {m.user_id: m for m in db.session.query(InstanceMembership).filter_by(instance_id=instance.id)}
    users = db.session.query(User).filter(db.or_(User.is_admin.is_(True), User.id.in_(list(memberships) or [0])))
    return [_member(u, memberships.get(u.id), me_id) for u in users.order_by(User.email)]


def _membership(instance, user_id) -> InstanceMembership:
    membership = (db.session.query(InstanceMembership)
                  .filter_by(instance_id=instance.id, user_id=user_id).first())
    if membership is None:
        user = db.session.get(User, user_id)
        if user is not None and user.is_admin:
            raise AccessError("Administrateur global : accès à toutes les instances, non modifiable ici.", status=409)
        raise AccessError("Membre introuvable.", status=404)
    return membership


def _ensure_an_admin_remains(instance, excluded: InstanceMembership) -> None:
    """Refuse de retirer ou rétrograder le dernier administrateur (hors administrateurs globaux)."""
    others = (db.session.query(InstanceMembership)
              .filter(InstanceMembership.instance_id == instance.id, InstanceMembership.role == ROLE_ADMIN,
                      InstanceMembership.id != excluded.id).count())
    if excluded.role == ROLE_ADMIN and others == 0:
        raise AccessError("L'instance doit garder au moins un administrateur.", status=409)


def platform_account(instance):
    """Compte billing de l'instance quand « Donner un accès » passe par billing, sinon None."""
    from app.services import billing_access
    account = getattr(instance, "provisioning", None)
    return account if account is not None and billing_access.enabled() else None


# Refus de billing → message pour l'administrateur (rien n'a été créé).
_BILLING_REFUSALS = {
    (403, "inviter_not_member"): (403, "Votre compte Ekylibre n'est pas rattaché à cette structure : vous ne "
                                      "pouvez pas donner d'accès."),
    (403, "wrong_realm"): (403, "Votre compte Ekylibre n'est pas celui de cet environnement."),
    (409, "app_not_entitled"): (409, "Lyvre n'est pas ouvert pour cette structure dans l'abonnement Ekylibre."),
    (409, "farm_suspended"): (409, "L'espace Ekylibre de cette structure est suspendu : aucun accès ne peut "
                                   "être donné."),
    (404, "unknown_farm"): (409, "Cette structure n'est plus connue d'Ekylibre : aucun accès ne peut être donné."),
    (429, "too_many_grants"): (429, "Trop d'accès donnés en une heure : réessayez plus tard."),
}
_UNAVAILABLE = "Ekylibre ne répond pas : l'accès n'a pas été donné, réessayez dans quelques minutes."


def _grant_by_billing(account, inviter, email: str, full_name: str | None):
    """Accès donné par billing avant toute écriture locale ; AccessError si billing refuse ou ne répond pas."""
    from app import oidc
    from app.models.provisioning import OidcIdentity
    from app.services import billing_access
    issuer = oidc.issuer()
    identity = (db.session.query(OidcIdentity).filter_by(user_id=inviter.id, issuer=issuer).first()
                if inviter is not None and issuer else None)
    if identity is None:
        raise AccessError("Pour donner un accès, connectez-vous avec votre compte Ekylibre.", status=403,
                          code="ekylibre_account_required")
    try:
        return billing_access.grant(account.farm_id, email=email, full_name=full_name,
                                    inviter_issuer=identity.issuer, inviter_sub=identity.sub)
    except billing_access.BillingAccessError as exc:
        if exc.status == 422:
            raise AccessError("Adresse ou nom refusés par Ekylibre.", "email") from None
        status, message = _BILLING_REFUSALS.get((exc.status, exc.code), (503, _UNAVAILABLE))
        code = "billing_unavailable" if status == 503 else None
        raise AccessError(message, status=status, code=code) from None


def add_member(instance, data: dict, by_user) -> tuple[User, bool, object | None]:
    """`{user_id | email, role, full_name?, password?}` : compte existant, ou créé si `password` est
    fourni ; sur la plateforme Ekylibre, créé sans mot de passe (ignoré s'il est fourni). Sur une
    instance de billing configurée pour les accès, billing donne d'abord l'accès (identité Ekylibre).
    Renvoie (utilisateur, créé ?, réponse de billing ou None) ; commit."""
    from app import oidc
    role = _role(data.get("role"))
    if data.get("user_id") not in (None, ""):
        user = _existing_user(data.get("user_id"))
        email = user.email.lower()
    else:
        email = _email(data.get("email"))
        user = _user_by_email(email)
        if user is not None and user.is_admin:
            raise AccessError("Administrateur global : il a déjà accès à toutes les instances.", status=409)
    created = user is None
    full_name = _full_name(data.get("full_name"))
    if created and not oidc.password_login_admin_only() and len(str(data.get("password") or "")) < MIN_PASSWORD:
        raise AccessError("Aucun compte avec cet email : saisissez un mot de passe initial "
                          f"({MIN_PASSWORD} caractères au moins) pour le créer.", "password")
    if not created and db.session.query(InstanceMembership).filter_by(user_id=user.id,
                                                                     instance_id=instance.id).first():
        raise AccessError(f"{user.email} a déjà accès à cette instance.",
                          "user_id" if data.get("user_id") not in (None, "") else "email")
    account = platform_account(instance)
    granted = None
    if account is not None:
        granted = _grant_by_billing(account, by_user, email, full_name or (user.full_name if user else None))
    if created and oidc.password_login_admin_only():
        user = create_user(email, full_name, None)
    elif created:
        user = create_user(email, full_name, str(data["password"]))
    db.session.add(InstanceMembership(user_id=user.id, instance_id=instance.id, role=role,
                                      created_by_user_id=by_user.id if by_user else None))
    db.session.commit()
    return user, created, granted


def set_role(instance, user_id, role) -> InstanceMembership:
    membership = _membership(instance, user_id)
    role = _role(role)
    if role != ROLE_ADMIN:
        _ensure_an_admin_remains(instance, membership)
    membership.role = role
    db.session.commit()
    return membership


def remove_member(instance, user_id) -> str:
    """Retire l'accès ; renvoie l'email du membre retiré."""
    membership = _membership(instance, user_id)
    _ensure_an_admin_remains(instance, membership)
    email = membership.user.email
    db.session.delete(membership)
    db.session.commit()
    account = platform_account(instance)
    if account is not None:   # accès local déjà coupé ; billing au mieux (rapprochement horaire sinon)
        from app.services import billing_access
        billing_access.revoke(account.farm_id, email=email.lower())
    _forget_settings(instance, user_id)
    return email


def _forget_settings(instance, user_id) -> None:
    """Réglages du membre retiré (tableau de bord, favoris : lot TB1) : supprimés de la base de la structure si
    elle est ouverte (structure courante) ; sinon ils restent, jamais relus (l'utilisateur n'y entre plus)."""
    import logging

    from flask import g, has_app_context

    current = getattr(g, "current_instance", None) if has_app_context() else None
    if current is None or current.id != instance.id:
        return
    from app.services import user_settings
    try:
        user_settings.delete_for(int(user_id))
    except Exception:  # noqa: BLE001 — au mieux : le retrait de l'accès est déjà enregistré
        db.session.rollback()
        logging.getLogger(__name__).warning("Réglages de l'utilisateur %s non supprimés", user_id, exc_info=True)
