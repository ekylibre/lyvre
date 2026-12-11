"""Identité de la structure (instance courante) : lecture pour tous, modification par
l'administrateur de l'instance. Pour lui aussi : passage en partie double et sauvegarde .zip de la
structure (la restauration reste à l'administrateur global, app/api/instances.py)."""
from flask import current_app, g, jsonify, send_file
from flask_login import current_user

from app.access import instance_admin_required
from app.extensions import db
from app.services import associates, bookkeeping_mode, instance_backup, organization
from app.services.bookkeeping_mode import BookkeepingError
from app.services.instance_backup import BackupError
from app.services.catalog import format_rate
from app.tenant import is_association

from . import ApiError, bp, json_body, notice

# Champs propres à une structure : ignorés à l'écriture pour l'autre (rien n'est effacé en base).
ASSOCIATION_FIELDS = ("rna", "signatory_name", "signatory_title")
COMPANY_FIELDS = ("has_associates", "associate_interest_rate", "jei_since")


def organization_payload(org) -> dict:
    return {**{key: getattr(org, key) for key in organization.FIELDS}, "fec_ready": bool(org.siren),
            "share_capital": organization.share_capital_text(org), "rcs_mention": organization.rcs_mention(org),
            "has_associates": associates.enabled(), "has_deliveries": bool(getattr(g.get("current_instance"), "has_deliveries", False)),
            "associate_interest_rate": format_rate(org.associate_interest_rate_bp).replace(" %", ""),
            "jei_since": org.jei_since.isoformat() if org.jei_since else None,
            "vat_due_day": str(org.vat_due_day) if org.vat_due_day else "",
            "legal_form_code": org.legal_form_code, "created_on": org.created_on.isoformat() if org.created_on else None,
            "backup_available": _backup_available()}


def _backup_available() -> bool:
    """Sauvegarde .zip en libre-service : instances SQLite seulement (Postgres : pg_dump côté serveur)."""
    instance = g.get("current_instance")
    return instance is not None and instance_backup.is_sqlite_instance(instance)


@bp.route("/organization")
def organization_get():
    return jsonify(item=organization_payload(organization.get()))


@bp.route("/organization", methods=["PUT"])
@instance_admin_required
def organization_update():
    data = json_body()
    for key in COMPANY_FIELDS if is_association() else ASSOCIATION_FIELDS:
        data.pop(key, None)
    instance = g.current_instance
    was_enabled = bool(instance.has_associates)
    org, errors = organization.update(data)
    if errors:
        raise ApiError("validation_error", "Champs invalides.", status=422, fields=errors)
    if "has_associates" in data:
        instance.has_associates = bool(data["has_associates"])  # base méta, même session
        db.session.commit()
    if "has_deliveries" in data:  # lot L1 : module Livraisons (toutes structures)
        instance.has_deliveries = bool(data["has_deliveries"])
        db.session.commit()
    notices = [notice("Identité de la structure enregistrée.")]
    if was_enabled and not instance.has_associates:
        # Désactivation avec des comptes courants non soldés : avertissement, sans refus (F1.3).
        open_accounts = [a for a in associates.listing()["items"] if a["balance_cents"]]
        if open_accounts:
            names = ", ".join(a["name"] for a in open_accounts)
            notices.append(notice(f"Module Associés désactivé alors que des comptes courants ne sont pas soldés : "
                                  f"{names}. Les données sont conservées.", "warning"))
    return jsonify(item=organization_payload(org), notices=notices)


@bp.route("/organization/double-entry", methods=["POST"])
@instance_admin_required
def organization_double_entry():
    """Passage de la comptabilité simplifiée à la partie double par l'administrateur de la structure
    (irréversible ici : le retour au simple reste à l'administrateur global, fiche Instance)."""
    instance = g.current_instance
    if instance.bookkeeping != "simple":
        raise ApiError("conflict", "La comptabilité est déjà tenue en partie double.", 409)
    try:
        messages = bookkeeping_mode.change(instance, "double")
    except BookkeepingError as exc:
        raise ApiError("conflict" if exc.status == 409 else "validation_error", exc.message, exc.status) from None
    db.session.commit()
    current_app.logger.info("Instance %s : passage en partie double par l'utilisateur %s.",
                            instance.slug, current_user.id)
    return jsonify(bookkeeping=instance.bookkeeping, notices=[
        notice("Comptabilité tenue en partie double : écritures, plan comptable, états complets et clôture "
               "sont disponibles."), *(notice(text, level) for text, level in messages)])


@bp.route("/organization/backup")
@instance_admin_required
def organization_backup():
    """Sauvegarde complète (.zip : base et pièces jointes) de la structure courante, pour son
    administrateur. Aucun paramètre : l'instance est celle de la session, jamais une autre. L'archive
    est écrite dans un fichier temporaire (non conservé) puis envoyée par morceaux."""
    instance = g.current_instance
    if not instance_backup.is_sqlite_instance(instance):
        raise ApiError("conflict", "Sauvegarde disponible uniquement pour les instances SQLite : contactez "
                       "l'administrateur du serveur.", 409)
    try:
        handle, filename = instance_backup.export_archive(instance)
    except BackupError as exc:
        raise ApiError("backup_failed", str(exc), status=422) from None
    current_app.logger.info("Instance %s : sauvegarde %s téléchargée par l'utilisateur %s.",
                            instance.slug, filename, current_user.id)
    return send_file(handle, mimetype="application/zip", as_attachment=True, download_name=filename,
                     max_age=0)
