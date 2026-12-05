"""Provisioning par billing et connexion par le compte Ekylibre (lot L4, doc/provisioning.md) — méta-base.

- `ProvisioningAccount` : une Instance créée par billing pour une ferme (`farm_id`), son titulaire
  (`issuer`, `sub`) et ses options ; l'état actif/suspendu est `Instance.is_active`.
- `ProvisioningJob` : opération longue (jeu d'exemple, export, import, purge), suivie par billing ;
  garde la trace d'une purge (pas de clé étrangère vers l'Instance).
- `OidcIdentity` : lien d'un utilisateur à son identité Keycloak, par `(issuer, sub)`, jamais par l'e-mail.
"""
import json
import uuid
from datetime import datetime

from app.extensions import db


class ProvisioningAccount(db.Model):
    __tablename__ = "provisioning_accounts"
    __bind_key__ = "meta"

    instance_id = db.Column(db.Integer, db.ForeignKey("instances.id", ondelete="CASCADE"), primary_key=True)
    farm_id = db.Column(db.String(36), unique=True, nullable=False, index=True)
    idempotency_key = db.Column(db.String(200), unique=True, nullable=False)
    holder_issuer = db.Column(db.String(300), nullable=False)
    holder_sub = db.Column(db.String(255), nullable=False)
    options = db.Column(db.Text, nullable=False, default="[]")
    quotas = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    instance = db.relationship("Instance", backref=db.backref("provisioning", uselist=False, cascade="all, delete-orphan"))

    def options_list(self) -> list:
        return json.loads(self.options or "[]")

    def quotas_dict(self) -> dict:
        return json.loads(self.quotas or "{}")


class ProvisioningJob(db.Model):
    __tablename__ = "provisioning_jobs"
    __bind_key__ = "meta"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    farm_id = db.Column(db.String(36), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)      # sample_load, sample_clear, export, import, purge
    state = db.Column(db.String(10), nullable=False, default="queued")   # queued, running, done, failed
    params = db.Column(db.Text, nullable=False, default="{}")
    result = db.Column(db.Text, nullable=True)
    error = db.Column(db.Text, nullable=True)
    # Export : lien de téléchargement (haché, usage unique, 24 h).
    download_hash = db.Column(db.String(64), nullable=True)
    download_expires_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    started_at = db.Column(db.DateTime, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=True)

    def result_dict(self):
        return json.loads(self.result) if self.result else None


class OidcIdentity(db.Model):
    __tablename__ = "oidc_identities"
    __bind_key__ = "meta"
    __table_args__ = (db.UniqueConstraint("issuer", "sub", name="uq_oidc_issuer_sub"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    issuer = db.Column(db.String(300), nullable=False)
    sub = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    last_login_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", backref=db.backref("oidc_identities", cascade="all, delete-orphan"))
