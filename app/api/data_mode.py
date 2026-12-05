"""Données d'une Instance de billing (lot L4, C-12 et C-13 ; doc/provisioning.md).

- garde : dans une Instance ``sample`` (jeu d'exemple), les imports de données sont refusés (``409``) tant que
  le titulaire n'est pas reparti à vide : exemple et réel ne se mélangent jamais ;
- passage ``empty`` → ``real`` à la première écriture de données réussie (session, préférences et accès ne
  comptent pas) : billing ne charge plus de jeu d'exemple par-dessus ;
- ``POST /api/v1/instance/start-fresh`` : « Repartir à vide pour mes données » (administrateur de l'Instance) :
  base neuve, pièces jointes effacées, ``real``.
"""
from __future__ import annotations

from flask import current_app, g, jsonify, request

from app.access import instance_admin_required

from . import READ_ONLY_ALLOWED, WRITE_METHODS, ApiError, bp, error_response, notice

# Imports de données (fichiers, logiciels tiers, relevés) : refusés en mode exemple.
SAMPLE_REFUSED = {
    "api.imports_fec", "api.imports_isa", "api.imports_ofx", "api.imports_sheet", "api.imports_activities_create",
    "api.imports_ekylibre_upload", "api.imports_ekylibre_run", "api.odoo_import", "api.associates_import_run",
    "api.work_times_import", "api.stock_import", "api.stock_file_upload", "api.crop_standards_import",
    "api.bank_statements_upload", "api.bank_statements_fetch", "api.activity_report_eco_import",
    "api.instances_restore", "api.instances_import",
}
# Écritures qui ne font pas passer une Instance vide en réelle.
NOT_DATA = READ_ONLY_ALLOWED | {"api.instance_start_fresh", "api.select_instance"}
SAMPLE_MESSAGE = ("Instance en mode exemple : import impossible. Choisissez « Repartir à vide pour mes données » "
                  "pour importer vos propres données.")


def _instance():
    return getattr(g, "current_instance", None)


@bp.before_request
def _sample_guard():
    g.empty_instance_id = None
    inst = _instance()
    if inst is None:
        return None
    if inst.data_mode == "sample" and request.endpoint in SAMPLE_REFUSED:
        return error_response("sample_mode", SAMPLE_MESSAGE, 409)
    if (inst.data_mode == "empty" and request.method in WRITE_METHODS and request.endpoint not in NOT_DATA
            and getattr(g, "api_key", None) is None):
        g.empty_instance_id = inst.id      # lu ici, avant la vue : l'après-requête ne relit pas l'Instance
    return None


@bp.after_request
def _first_real_write(response):
    instance_id = g.pop("empty_instance_id", None)
    if instance_id is not None and 200 <= response.status_code < 300:
        from app.extensions import db
        from app.models import Instance
        db.session.query(Instance).filter(Instance.id == instance_id, Instance.data_mode == "empty") \
            .update({Instance.data_mode: "real"}, synchronize_session=False)
        db.session.commit()
    return response


@bp.route("/instance/start-fresh", methods=["POST"])
@instance_admin_required
def instance_start_fresh():
    from app.provisioning import sample

    inst = _instance()
    if inst.data_mode != "sample":
        raise ApiError("conflict", "Seule une instance en mode exemple repart à vide.", 409)
    try:
        sample.clear(current_app._get_current_object(), inst.slug, "real")
    except sample.DataModeConflict as error:
        raise ApiError("conflict", str(error), 409) from None
    return jsonify(data_mode="real", notices=[notice("Instance vidée : vous pouvez saisir et importer vos données.")])
