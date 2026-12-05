"""Purge d'une Instance de billing (``DELETE /accounts/{farm_id}``, doc/provisioning.md).

Réservée à une Instance suspendue. Supprime la ligne de l'Instance et tout ce qui la cite dans la
méta-base (adhésions, clés d'API…), sa base, ses pièces jointes et ses exports, puis les comptes venus
du compte Ekylibre (identité Keycloak) qui n'ont plus aucun accès. La ligne de l'opération reste comme
trace : l'Instance répond ensuite ``410``.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from flask import current_app

from app.extensions import db
from app.models import Instance, InstanceMembership, User
from app.models.provisioning import OidcIdentity


class PurgeRefused(Exception):
    pass


def _delete_instance_rows(inst_id: int) -> None:
    """Comme `demo_load._drop_staging` : les ON DELETE CASCADE ne sont pas appliqués par SQLite ici."""
    for mapper in Instance.registry.mappers:
        table = mapper.local_table
        if table is Instance.__table__ or table.metadata is not Instance.metadata:
            continue
        for column in table.columns:
            if any(fk.column.table is Instance.__table__ for fk in column.foreign_keys):
                db.session.query(mapper.class_).filter(column == inst_id).delete(synchronize_session=False)
    db.session.query(Instance).filter(Instance.id == inst_id).delete(synchronize_session=False)


def purge(app, farm_id: str) -> dict:
    from app.services.attachments import uploads_dir_for
    from app.services.instance_provisioning import database_file_for_url
    from app.tenant import clear_engine_cache

    from .accounts import account_for
    from .sample import instance_lock

    with app.app_context():
        account = account_for(farm_id)
        if account is None:
            raise PurgeRefused("Instance introuvable.")
        lock = instance_lock(account.instance_id)
    with lock, app.app_context():
        account = account_for(farm_id)
        inst = account.instance
        if inst.is_active:
            raise PurgeRefused("Instance active : la suspendre avant de la purger.")
        inst_id, slug = inst.id, inst.slug
        db_file = database_file_for_url(inst.database_url)
        member_ids = [m.user_id for m in inst.memberships]
        clear_engine_cache(inst_id)
        _delete_instance_rows(inst_id)
        db.session.commit()
        removed_users = 0
        for user_id in member_ids:
            user = db.session.get(User, user_id)
            if user is None or user.is_admin:
                continue
            has_identity = db.session.query(OidcIdentity).filter_by(user_id=user_id).first() is not None
            still_member = db.session.query(InstanceMembership).filter_by(user_id=user_id).first() is not None
            if has_identity and not still_member:
                db.session.query(OidcIdentity).filter_by(user_id=user_id).delete(synchronize_session=False)
                db.session.delete(user)
                removed_users += 1
        db.session.commit()
        if db_file is not None:
            for suffix in ("", "-wal", "-shm", "-journal"):
                Path(f"{db_file}{suffix}").unlink(missing_ok=True)
        shutil.rmtree(uploads_dir_for(slug), ignore_errors=True)
        shutil.rmtree(Path(current_app.instance_path) / "exports" / farm_id, ignore_errors=True)
        app.logger.warning("[provisioning] instance %s (ferme %s) purgée ; %d compte(s) supprimé(s)",
                           slug, farm_id[:8], removed_users)
        return {"purged": True, "slug": slug, "users_removed": removed_users}


def job_purge(app, farm_id: str, params: dict) -> dict:
    return purge(app, farm_id)
