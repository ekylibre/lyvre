"""Comptes de billing : une Instance par ferme (C-10 ; doc/provisioning.md).

- slug ``f-<8 premiers caractères du farm_id>``, plan comptable ``agri`` ; base créée vide
  (`provision_sqlite_database`), ``data_mode = empty`` ;
- titulaire administrateur de l'Instance, relié à son identité Keycloak par ``(issuer, sub)`` ;
  à défaut, par l'e-mail que donne billing (la connexion, elle, ne lie jamais par l'e-mail, C-7) ;
- idempotent : même clé ou même ``farm_id`` → la même Instance.
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from flask import current_app
from sqlalchemy import func, text

from app.extensions import db
from app.models import Instance, InstanceMembership, User
from app.models.instance_membership import ROLE_ADMIN
from app.models.provisioning import OidcIdentity, ProvisioningAccount


class ProvisioningConflict(Exception):
    pass


def slug_for(farm_id: str) -> str:
    return f"f-{farm_id[:8].lower()}"


def instance_url(farm_id: str) -> str:
    base = (current_app.config.get("APP_BASE_URL") or "").rstrip("/")
    return f"{base}/"


def account_for(farm_id: str) -> ProvisioningAccount | None:
    return db.session.query(ProvisioningAccount).filter_by(farm_id=farm_id.lower()).first()


def _view(account: ProvisioningAccount) -> dict:
    return {"external_id": account.farm_id, "url": instance_url(account.farm_id), "data_mode": account.instance.data_mode,
            "slug": account.instance.slug}


def holder_user(holder: dict) -> User:
    """Utilisateur du titulaire : par son identité Keycloak, sinon par son e-mail (donné par billing, de
    confiance ; la connexion, elle, ne lie jamais par l'e-mail), sinon créé sans mot de passe utilisable."""
    issuer = holder["issuer"].rstrip("/")
    identity = db.session.query(OidcIdentity).filter_by(issuer=issuer, sub=holder["sub"]).first()
    if identity:
        return identity.user
    email = holder["email"].strip().lower()
    user = db.session.query(User).filter(func.lower(User.email) == email).first()
    if user is None:
        user = User(email=email, full_name=(holder.get("name") or "").strip()[:200] or email, is_admin=False,
                    is_active=True)
        user.set_password(secrets.token_urlsafe(32))
        db.session.add(user)
        db.session.flush()
    elif db.session.query(OidcIdentity).filter_by(user_id=user.id, issuer=issuer).first():
        raise ProvisioningConflict("Le compte Lyvre de cet e-mail est déjà relié à une autre identité Ekylibre.")
    db.session.add(OidcIdentity(user_id=user.id, issuer=issuer, sub=holder["sub"]))
    return user


def provision_account(data: dict) -> tuple[bool, dict]:
    """Crée l'Instance (True) ou renvoie celle déjà créée (False). Lève ProvisioningConflict."""
    from app.services import external_config
    from app.services.instance_provisioning import build_sqlite_url, discard_sqlite_database, provision_sqlite_database

    farm_id = data["farm_id"].lower()
    by_key = db.session.query(ProvisioningAccount).filter_by(idempotency_key=data["idempotency_key"]).first()
    if by_key and by_key.farm_id != farm_id:
        raise ProvisioningConflict("Clé d'idempotence déjà utilisée pour une autre ferme.")
    existing = account_for(farm_id)
    if existing:
        return False, _view(existing)
    slug = slug_for(farm_id)
    if db.session.query(Instance).filter_by(slug=slug).first():
        raise ProvisioningConflict(f"Une instance Lyvre porte déjà le nom {slug}.")

    farm = data.get("farm") or {}
    holder = data["holder"]
    label = (farm.get("legal_name") or holder.get("name") or holder["email"]).strip()[:200]
    chart = "agri"
    database_url = build_sqlite_url(slug)
    provision_sqlite_database(database_url, chart=chart)
    try:
        inst = Instance(slug=slug, label=label, database_url=database_url, chart=chart, bookkeeping="double",
                        has_associates=False, is_active=True, data_mode="empty",
                        integrations=json.dumps({"enabled": sorted(external_config.recommended(chart)), "dismissed": []}))
        db.session.add(inst)
        db.session.flush()
        user = holder_user(holder)
        db.session.add(InstanceMembership(user_id=user.id, instance_id=inst.id, role=ROLE_ADMIN))
        account = ProvisioningAccount(instance_id=inst.id, farm_id=farm_id, idempotency_key=data["idempotency_key"],
                                      holder_issuer=holder["issuer"].rstrip("/"), holder_sub=holder["sub"],
                                      options=json.dumps(data.get("options") or []),
                                      quotas=json.dumps(data.get("quotas") or {}))
        db.session.add(account)
        db.session.commit()
    except Exception:
        db.session.rollback()
        discard_sqlite_database(database_url)
        raise
    return True, _view(account)


def account_state(account: ProvisioningAccount) -> dict:
    inst = account.instance
    return {"status": "active" if inst.is_active else "suspended", "data_mode": inst.data_mode,
            "created_at": account.created_at.isoformat() + "Z", "options": account.options_list(),
            "quotas": account.quotas_dict()}


def patch_account(account: ProvisioningAccount, patch: dict) -> dict:
    from app.tenant import clear_engine_cache

    if "status" in patch:
        account.instance.is_active = patch["status"] == "active"
    if "options" in patch:
        account.options = json.dumps(patch["options"])
    if "quotas" in patch:
        quotas = dict(patch["quotas"])
        kept = account.quotas_dict().get("assistant")      # réglé par PATCH …/assistant, pas ici
        quotas.pop("assistant", None)
        if kept is not None:
            quotas["assistant"] = kept
        account.quotas = json.dumps(quotas)
    account.updated_at = datetime.utcnow()
    db.session.commit()
    clear_engine_cache(account.instance_id)
    return account_state(account)


def _dir_bytes(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) if path.is_dir() else 0


def storage_bytes(inst: Instance) -> int:
    from app.services.instance_provisioning import database_file_for_url

    total = 0
    db_file = database_file_for_url(inst.database_url)
    if db_file:
        for suffix in ("", "-wal", "-shm"):
            f = Path(f"{db_file}{suffix}")
            total += f.stat().st_size if f.is_file() else 0
    return total + _dir_bytes(Path(current_app.instance_path, "uploads", inst.slug))


# Compteurs agrégés (M4, sans libellé ni montant, R4) : requêtes en lecture sur la base de l'Instance.
COUNTERS = {
    "entries": "SELECT count(*) FROM journal_entries",
    "documents": "SELECT count(*) FROM entry_attachments WHERE removed_at IS NULL",
    "invoices_issued": "SELECT count(*) FROM sales WHERE kind = 'invoice' AND issued_at IS NOT NULL",
    "reconciliations": "SELECT count(*) FROM bank_transactions WHERE reconciled = 1",
}


def account_usage(account: ProvisioningAccount) -> dict:
    from app.tenant import get_tenant_engine

    inst = account.instance
    members = [m.user for m in inst.memberships]
    logins = [u.last_login_at for u in members if u.last_login_at]
    now = datetime.utcnow()
    from . import assistant as platform

    counters = {}
    with get_tenant_engine(inst).connect() as conn:
        for name, query in COUNTERS.items():
            try:
                counters[name] = int(conn.execute(text(query)).scalar() or 0)
            except Exception:  # noqa: BLE001 — table absente d'un ancien schéma : compteur omis
                counters[name] = None
        try:
            counters.update(platform.usage_counters(conn, platform.of_account(account), now))
        except Exception:  # noqa: BLE001 — tables de l'assistant absentes d'un ancien schéma : compteurs omis
            current_app.logger.warning("[provisioning] compteurs de l'assistant illisibles (ferme %s)",
                                       account.farm_id[:8])
    last_export = None
    from app.models.provisioning import ProvisioningJob
    job = (db.session.query(ProvisioningJob).filter_by(farm_id=account.farm_id, kind="export", state="done")
           .order_by(ProvisioningJob.finished_at.desc()).first())
    if job and job.finished_at:
        last_export = job.finished_at.isoformat() + "Z"
    return {
        "last_login_at": max(logins).isoformat() + "Z" if logins else None,
        "active_users_7d": sum(1 for t in logins if now - t <= timedelta(days=7)),
        "active_users_30d": sum(1 for t in logins if now - t <= timedelta(days=30)),
        "counters": counters,
        "storage_bytes": storage_bytes(inst),
        "last_export_at": last_export,
    }


def account_members(account: ProvisioningAccount) -> list[dict]:
    """Membres de l'Instance pour le rapprochement des accès de billing (C-4) : e-mail, rôle et
    identités Ekylibre liées (``issuer``, ``sub``). Les administrateurs globaux n'y figurent pas."""
    members = (db.session.query(InstanceMembership).filter_by(instance_id=account.instance_id)
               .join(User, User.id == InstanceMembership.user_id).order_by(User.email))
    items = []
    for membership in members:
        user = membership.user
        identities = (db.session.query(OidcIdentity).filter_by(user_id=user.id)
                      .order_by(OidcIdentity.issuer).all())
        items.append({"email": user.email.lower(), "role": membership.role, "is_active": user.is_active,
                      "identities": [{"issuer": i.issuer, "sub": i.sub} for i in identities]})
    return items
