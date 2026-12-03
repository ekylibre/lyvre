"""Ventes, lot S5 : factures récurrentes (échéancier, préparation des échéances, émission en lot),
baux (dépôt de garantie), quittances et reçus de loyer."""
from contextlib import contextmanager
from datetime import date
from io import BytesIO

from flask import jsonify, request, send_file
from flask_login import current_user

from app.extensions import db
from app.models import (
    Account, BankAccount, Lease, LeaseItem, LeaseRevision, LeaseSignature, Recurrence, RentIndex, RentReceipt, Sale,
)
from app.models.sale import FREQUENCIES, WEEKDAYS, WEEKLY_FREQUENCIES
from app.access import instance_admin_required
from app.services import (
    external_config, geodata, lease_documents, lease_signatures, leases, organization, recurrence, sale_entry,
)
from app.services import rent_revision
from app.services.lease_documents import LeaseDocumentError
from app.services.rent_revision import RevisionError
from app.services.sale_entry import SaleError

from . import ApiError, bp, get_or_404, invalid, json_body, notice, require_integration
from .sales import _line, _require_channel, sale_row


@contextmanager
def _errors():
    try:
        yield
    except (SaleError, LeaseDocumentError, RevisionError) as exc:
        db.session.rollback()
        if exc.status == 422:
            raise invalid(exc.message, exc.field) from None
        raise ApiError("conflict", exc.message, status=exc.status) from None


def _iso(value):
    return value.isoformat() if value else None


def recurrence_payload(rec: Recurrence, detail: bool = False) -> dict:
    t = rec.template
    lease = Lease.query.filter_by(recurrence_id=rec.id).first()
    row = {"id": rec.id, "label": rec.label, "frequency": rec.frequency, "frequency_label": FREQUENCIES[rec.frequency],
           "due_day": rec.due_day, "start_date": _iso(rec.start_date), "end_date": _iso(rec.end_date),
           "in_advance": rec.in_advance, "next_date": _iso(rec.next_date), "qonto_emit": rec.qonto_emit,
           "active": rec.active, "client": {"id": t.entity_id, "name": t.entity.name}, "total_cents": t.total_cents,
           "lease": {"id": lease.id, "unit_label": lease.unit_label} if lease else None,
           "invoices": Sale.query.filter_by(recurrence_id=rec.id).count(),
           # Lot L3 : commande permanente (cible) et jour de livraison des fréquences hebdomadaires.
           "target_kind": rec.target_kind, "weekday": rec.weekday,
           "weekday_label": WEEKDAYS[rec.weekday] if rec.weekday is not None else None}
    if detail:
        row.update(operation_type=t.operation_type, terms=t.terms or "", header=t.header or "", footer=t.footer or "",
                   purchase_order=t.purchase_order or "", lines=[_line(l) for l in t.lines])
    return row


# ------------------------------------------------------------------ récurrences

@bp.route("/recurrences")
def recurrences_list():
    """`?target=order` : commandes permanentes (lot L3) ; sinon les factures récurrentes."""
    target = "order" if request.args.get("target") == "order" else "invoice"
    rows = (Recurrence.query.filter(Recurrence.target_kind == target)
            .order_by(Recurrence.active.desc(), Recurrence.next_date).all())
    frequencies = {k: v for k, v in FREQUENCIES.items() if target == "order" or k not in WEEKLY_FREQUENCIES}
    return jsonify(items=[recurrence_payload(r) for r in rows],
                   meta={"frequencies": [{"value": k, "label": v} for k, v in frequencies.items()],
                         "weekdays": [{"value": str(i), "label": d} for i, d in enumerate(WEEKDAYS)]})


@bp.route("/recurrences", methods=["POST"])
def recurrences_create():
    with _errors():
        rec = recurrence.create(json_body())
    return jsonify(item=recurrence_payload(rec, True), notices=[notice("Facture récurrente enregistrée.")]), 201


@bp.route("/recurrences/<int:rec_id>")
def recurrences_detail(rec_id):
    return jsonify(item=recurrence_payload(get_or_404(Recurrence, rec_id, "Récurrence introuvable."), True))


@bp.route("/recurrences/<int:rec_id>", methods=["PATCH"])
def recurrences_update(rec_id):
    rec = get_or_404(Recurrence, rec_id, "Récurrence introuvable.")
    if Lease.query.filter_by(recurrence_id=rec.id).first() and "lines" in json_body():
        raise ApiError("conflict", "Loyer d'un bail : modifiez le bail.", status=409)
    with _errors():
        recurrence.update(rec, json_body())
    return jsonify(item=recurrence_payload(rec, True), notices=[notice("Facture récurrente enregistrée.")])


@bp.route("/recurrences/<int:rec_id>", methods=["DELETE"])
def recurrences_delete(rec_id):
    rec = get_or_404(Recurrence, rec_id, "Récurrence introuvable.")
    if Lease.query.filter_by(recurrence_id=rec.id).first():
        raise ApiError("conflict", "Loyer d'un bail : arrêtez le bail plutôt.", status=409)
    recurrence.delete(rec)
    return jsonify(notices=[notice("Facture récurrente supprimée (les factures déjà faites restent).")])


@bp.route("/sales/due")
def sales_due():
    """Applique les révisions de loyer arrivées (avant), prépare les échéances arrivées (brouillons), puis
    liste les brouillons récurrents à émettre."""
    revised = rent_revision.revise_due()
    prepared = recurrence.prepare_due()
    return jsonify(items=[sale_row(s) for s in recurrence.due_drafts()], meta={"prepared": prepared, "revisions": revised})


@bp.route("/sales/issue-batch", methods=["POST"])
def sales_issue_batch():
    """`{ids, send}` : émission en lot (et envoi par email si `send`)."""
    data = json_body()
    ids = data.get("ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(i, int) for i in ids):
        raise invalid("Choisissez les factures à émettre.", "ids")
    if data.get("send"):
        _require_channel(Sale.query.filter(Sale.id.in_(ids)).all())
    result = recurrence.issue_batch(ids, send=bool(data.get("send")))
    notices = [notice(f"{result['issued']} facture(s) émise(s)" + (f", {result['sent']} envoyée(s)" if data.get("send") else "") + ".",
                      "success" if result["issued"] else "info")]
    notices += [notice(e, "warning") for e in result["errors"][:10]]
    return jsonify(result=result, notices=notices)


# ------------------------------------------------------------------ baux

def _options(choices: dict) -> list[dict]:
    return [{"value": k, "label": v} for k, v in choices.items()]


def item_payload(item: LeaseItem) -> dict:
    return {"id": item.id, "position": item.position, "letter": item.letter or "", "label": item.label,
            "nature": item.nature, "area_m2": item.area_m2, "built_m2": item.built_m2,
            "billing_unit": item.billing_unit, "unit_price_cents": item.unit_price_cents,
            "annual_cents": item.annual_cents, "cadastral_refs": item.cadastral_refs or [],
            "source": item.source, "partial": item.partial, "has_geometry": item.geometry is not None,
            "geometry": item.geometry}


def lease_payload(lease: Lease, detail: bool = False) -> dict:
    rec = lease.recurrence
    row = {"id": lease.id, "status": lease.status, "unit_label": lease.unit_label,
           "tenant": {"id": lease.entity_id, "name": lease.entity.name},
           "address_line1": lease.address_line1 or "", "address_line2": lease.address_line2 or "",
           "postal_code": lease.postal_code or "", "city": lease.city or "", "start_date": _iso(lease.start_date),
           "end_date": _iso(lease.end_date), "rent_cents": lease.rent_cents, "charges_cents": lease.charges_cents,
           "annual_cents": leases.annual_total(lease),
           "due_day": lease.due_day, "deposit_cents": lease.deposit_cents, "active": lease.active,
           "deposit_entry": {"id": lease.deposit_entry_id, "reference": lease.deposit_entry.reference}
           if lease.deposit_entry else None,
           "rent_account_code": lease.rent_account.code if lease.rent_account else "",
           "charges_account_code": lease.charges_account.code if lease.charges_account else "",
           "next_date": _iso(rec.next_date) if rec else None, "frequency": rec.frequency if rec else "monthly",
           "in_advance": rec.in_advance if rec else True, "qonto_emit": rec.qonto_emit if rec else False,
           "vat_rate": leases._vat_rate(lease), "notes": lease.notes or "",
           "kind": lease.kind or "", "kind_label": leases.KINDS.get(lease.kind, ""),
           "premises_label": lease.premises_label or "", "signed_on_place": lease.signed_on_place or "",
           "index_code": lease.index_code or "", "index_reference_period": lease.index_reference_period or "",
           "index_reference_value": str(lease.index_reference_value) if lease.index_reference_value is not None else "",
           "revision_months": str(lease.revision_months or ""), "next_revision_date": _iso(lease.next_revision_date),
           "revise_deposit": lease.revise_deposit,
           "document": {"generated_at": _iso(lease.document_generated_at), "edited": lease.document_edited,
                        "frozen": lease.document_html is not None,
                        "preview_url": f"/api/v1/leases/{lease.id}/preview.pdf"}}
    if detail:
        row["items"] = [item_payload(i) for i in lease.items]
        row["signature"] = signature_payload(lease_signatures.current(lease))
        planned, problems = lease_signatures.planned(lease)
        row["signers_planned"] = [{"role": s["role"], "name": s["name"], "email": s["email"]} for s in planned]
        row["signature_problems"] = problems
        row["locked"] = bool(row["signature"] and row["signature"]["status"] in ("sent", "completed"))
        row["revisions"] = [revision_payload(r) for r in reversed(lease.revisions)]
        sales = Sale.query.filter_by(lease_id=lease.id).order_by(Sale.issue_date.desc(), Sale.id.desc()).all()
        row["invoices"] = [{**sale_row(s), "service_start": _iso(s.service_start), "service_end": _iso(s.service_end)}
                           for s in sales]
        row["receipts"] = [receipt_payload(r) for r in
                           RentReceipt.query.filter_by(lease_id=lease.id).order_by(RentReceipt.id.desc())]
    return row


def revision_payload(r: LeaseRevision) -> dict:
    return {"id": r.id, "due_date": _iso(r.due_date), "index_code": r.index_code, "status": r.status,
            "old_period": rent_revision.label_period(r.old_period), "new_period": rent_revision.label_period(r.new_period),
            "old_value": str(r.old_value) if r.old_value is not None else None,
            "new_value": str(r.new_value) if r.new_value is not None else None,
            "old_annual_cents": r.old_annual_cents, "new_annual_cents": r.new_annual_cents,
            "old_deposit_cents": r.old_deposit_cents, "new_deposit_cents": r.new_deposit_cents, "note": r.note,
            "letter_url": f"/api/v1/lease-revisions/{r.id}/letter.pdf" if r.status == "applied" else None}


def signature_payload(sig: LeaseSignature | None) -> dict | None:
    if sig is None:
        return None
    files = {kind: f"/api/v1/lease-signatures/{sig.id}/{kind}.pdf" for kind in ("sent", "signed", "audit")
             if lease_signatures.file_path(sig, kind) is not None}
    return {"id": sig.id, "status": sig.status, "status_label": lease_signatures.STATUS_LABELS[sig.status],
            "sent_at": _iso(sig.sent_at), "completed_at": _iso(sig.completed_at), "checked_at": _iso(sig.checked_at),
            "error": sig.error, "files": files,
            "signers": [{"role": s.role, "name": s.name, "email": s.email, "status": s.status,
                         "status_label": lease_signatures.SIGNER_LABELS.get(s.status, s.status),
                         "signed_at": _iso(s.signed_at), "declined_at": _iso(s.declined_at)} for s in sig.signers]}


def receipt_payload(r: RentReceipt) -> dict:
    return {"id": r.id, "kind": r.kind, "label": "Quittance" if r.kind == "quittance" else "Reçu",
            "period_start": _iso(r.period_start), "period_end": _iso(r.period_end), "paid_cents": r.paid_cents,
            "sale": {"id": r.sale_id, "number": r.sale.number}, "sent_at": _iso(r.sent_at),
            "pdf_url": f"/api/v1/rent-receipts/{r.id}/pdf"}


@bp.route("/leases")
def leases_list():
    rows = Lease.query.order_by(Lease.active.desc(), Lease.unit_label).all()
    return jsonify(items=[lease_payload(l) for l in rows], meta={
        "tenants": leases.tenant_options(), "kinds": _options(leases.KINDS), "natures": _options(leases.NATURES),
        "units": _options(leases.UNITS), "indexes": _options(leases.INDEXES),
        "frequencies": _options(FREQUENCIES),
        "accounts": [{"value": a.code, "label": f"{a.code} — {a.label}"} for a in
                     Account.query.filter(Account.code.like("7%"), Account.is_header.is_(False)).order_by(Account.code)],
        "bank_accounts": [{"value": str(b.id), "label": b.label} for b in BankAccount.query.order_by(BankAccount.label)],
        "qonto": external_config.scope_available("qonto", "sales")})


@bp.route("/leases", methods=["POST"])
def leases_create():
    """`draft: true` : étape 1 de l'assistant (brouillon) ; sinon bail en une fois (loyer d'échéance)."""
    data = json_body()
    with _errors():
        if data.get("draft"):
            lease = leases.create_draft(data)
            return jsonify(item=lease_payload(lease, True), notices=[notice("Brouillon de bail enregistré.")]), 201
        lease = leases.create(data)
    return jsonify(item=lease_payload(lease, True), notices=[notice(
        f"Bail enregistré : avis d'échéance préparés à partir du {lease.recurrence.next_date:%d/%m/%Y}.")]), 201


@bp.route("/leases/<int:lease_id>")
def leases_detail(lease_id):
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    if external_config.is_enabled("documenso") and external_config.is_configured("documenso"):
        lease_signatures.refresh_if_due(lease)  # statut de signature relu au plus une fois par minute
    return jsonify(item=lease_payload(lease, True))


@bp.route("/leases/<int:lease_id>", methods=["PATCH"])
def leases_update(lease_id):
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    with _errors():
        leases.update(lease, json_body())
    return jsonify(item=lease_payload(lease, True), notices=[notice("Bail enregistré.")])


@bp.route("/leases/<int:lease_id>", methods=["DELETE"])
def leases_delete(lease_id):
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    with _errors():
        leases.delete_draft(lease)
    return jsonify(notices=[notice("Brouillon de bail supprimé.")])


@bp.route("/leases/<int:lease_id>/items", methods=["POST"])
def lease_items_create(lease_id):
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    with _errors():
        item = leases.save_item(lease, json_body())
    return jsonify(item=item_payload(item), lease=lease_payload(lease, True)), 201


def _lease_item(lease_id, item_id) -> LeaseItem:
    item = LeaseItem.query.filter_by(id=item_id, lease_id=lease_id).first()
    if item is None:
        raise ApiError("not_found", "Ligne de bail introuvable.", status=404)
    return item


@bp.route("/leases/<int:lease_id>/items/<int:item_id>", methods=["PATCH"])
def lease_items_update(lease_id, item_id):
    item = _lease_item(lease_id, item_id)
    with _errors():
        leases.save_item(item.lease, json_body(), item)
    return jsonify(item=item_payload(item), lease=lease_payload(item.lease, True))


@bp.route("/leases/<int:lease_id>/items/<int:item_id>", methods=["DELETE"])
def lease_items_delete(lease_id, item_id):
    item = _lease_item(lease_id, item_id)
    lease = item.lease
    with _errors():
        leases.delete_item(item)
    return jsonify(lease=lease_payload(lease, True))


@bp.route("/leases/<int:lease_id>/activate", methods=["POST"])
def leases_activate(lease_id):
    """Étape 3 « Valider » : facturation ; brouillon → bail validé avec sa facture récurrente."""
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    was_draft = lease.status == "draft"
    with _errors():
        leases.activate(lease, json_body())
    message = (f"Bail validé : avis d'échéance préparés à partir du {lease.recurrence.next_date:%d/%m/%Y}."
               if was_draft else "Loyer et facturation enregistrés.")
    notices = [notice(message)]
    if was_draft and lease.kind:
        try:  # texte du bail figé à la validation ; un modèle en erreur ne bloque pas la validation
            lease_documents.generate(lease)
            db.session.commit()
        except LeaseDocumentError as exc:
            db.session.rollback()
            notices.append(notice(f"Texte du bail non rédigé : {exc.message}", "warning"))
    return jsonify(item=lease_payload(lease, True), notices=notices)


# ------------------------------------------------------------------ texte du bail (lot L2)

@bp.route("/leases/<int:lease_id>/preview.pdf")
def leases_preview(lease_id):
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    with _errors():
        pdf = lease_documents.render_pdf(lease)
    return send_file(BytesIO(pdf), mimetype="application/pdf", download_name=f"bail-{lease.id}.pdf")


@bp.route("/leases/<int:lease_id>/document")
def leases_document(lease_id):
    """Texte du bail (figé, sinon rendu depuis le modèle) pour la retouche."""
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    with _errors():
        body = lease_documents.current_html(lease)
    return jsonify(item={"body_html": body, "frozen": lease.document_html is not None, "edited": lease.document_edited})


@bp.route("/leases/<int:lease_id>/document", methods=["PUT"])
def leases_document_save(lease_id):
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    with _errors():
        lease_documents.save_document(lease, str(json_body().get("body_html") or ""))
    return jsonify(item=lease_payload(lease, True), notices=[notice("Texte du bail enregistré (retouché pour ce bail).")])


@bp.route("/leases/<int:lease_id>/document/regenerate", methods=["POST"])
def leases_document_regenerate(lease_id):
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    with _errors():
        lease_documents.generate(lease)
        db.session.commit()
    return jsonify(item=lease_payload(lease, True), notices=[notice("Texte du bail régénéré depuis le modèle.")])


# ------------------------------------------------------------------ modèles de bail (lot L2)

def template_payload(row, detail=False) -> dict:
    item = {"kind": row.kind, "title": row.title, "version": row.version, "reviewed": row.reviewed,
            "updated_at": _iso(row.updated_at)}
    if detail:
        item["body_html"] = row.body_html
    return item


@bp.route("/lease-templates")
@instance_admin_required
def lease_templates_list():
    rows = lease_documents.templates()
    return jsonify(items=[template_payload(r) for r in rows], meta={
        "fields": [{"value": f"{{{{ {key} }}}}", "label": label} for key, label in lease_documents.FIELDS],
        "leases": [{"value": str(l.id), "label": leases.lease_label(l), "kind": l.kind or ""}
                   for l in Lease.query.order_by(Lease.unit_label)]})


@bp.route("/lease-templates/<kind>")
@instance_admin_required
def lease_templates_detail(kind):
    with _errors():
        row = lease_documents.template_for(kind)
        db.session.commit()
    return jsonify(item=template_payload(row, True))


@bp.route("/lease-templates/<kind>", methods=["PUT"])
@instance_admin_required
def lease_templates_save(kind):
    with _errors():
        row = lease_documents.save_template(kind, str(json_body().get("body_html") or ""), current_user.get_id())
    return jsonify(item=template_payload(row, True), notices=[notice(
        "Modèle enregistré : il servira aux prochains baux (les textes déjà rédigés ne changent pas).")])


@bp.route("/lease-templates/<kind>/reset", methods=["POST"])
@instance_admin_required
def lease_templates_reset(kind):
    with _errors():
        row = lease_documents.reset_template(kind, current_user.get_id())
    return jsonify(item=template_payload(row, True), notices=[notice("Modèle livré rétabli (à relire).")])


@bp.route("/lease-templates/<kind>/preview", methods=["POST"])
@instance_admin_required
def lease_templates_preview(kind):
    """`{body_html, lease_id}` : PDF du modèle (non enregistré) appliqué à un bail."""
    data = json_body()
    lease = db.session.get(Lease, int(data["lease_id"])) if str(data.get("lease_id") or "").isdigit() else None
    if lease is None:
        raise invalid("Choisissez un bail pour l'aperçu.", "lease_id")
    with _errors():
        lease_documents.template_for(kind)
        body = lease_documents.sanitize(str(data.get("body_html") or ""))
        pdf = lease_documents.render_pdf(lease, body)
    return send_file(BytesIO(pdf), mimetype="application/pdf", download_name=f"apercu-{kind}.pdf")


@bp.route("/leases/<int:lease_id>/deposit", methods=["POST"])
def leases_deposit(lease_id):
    """`{paid_on, bank_account_id}` : encaissement du dépôt de garantie (165)."""
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    data = json_body()
    ba = db.session.get(BankAccount, int(data["bank_account_id"])) if str(data.get("bank_account_id") or "").isdigit() else None
    if ba is None:
        raise invalid("Choisissez le compte encaissé.", "bank_account_id")
    with _errors():
        leases.deposit(lease, sale_entry.parse_date(data.get("paid_on"), "Date", "paid_on") or date.today(), ba)
    return jsonify(item=lease_payload(lease, True), notices=[notice("Dépôt de garantie encaissé et comptabilisé (165).")])


# ------------------------------------------------------------------ quittances

@bp.route("/sales/<int:sale_id>/rent-receipt", methods=["POST"])
def sales_rent_receipt(sale_id):
    """Quittance (période soldée) ou reçu (paiement partiel) de la facture de loyer."""
    sale = get_or_404(Sale, sale_id, "Pièce introuvable.")
    with _errors():
        row = leases.receipt(sale)
    return jsonify(item=receipt_payload(row), notices=[notice(f"{receipt_payload(row)['label']} prête.")])


@bp.route("/rent-receipts/<int:receipt_id>/pdf")
def rent_receipts_pdf(receipt_id):
    row = get_or_404(RentReceipt, receipt_id, "Quittance introuvable.")
    path = leases.receipt_file(row)
    if path is None:
        raise ApiError("not_found", "PDF introuvable.", status=404)
    return send_file(path, mimetype="application/pdf", download_name=path.name)


@bp.route("/rent-receipts/<int:receipt_id>/send", methods=["POST"])
def rent_receipts_send(receipt_id):
    """`{to}` : envoi de la quittance au locataire (SMTP)."""
    row = get_or_404(RentReceipt, receipt_id, "Quittance introuvable.")
    require_integration("smtp")
    from app.services import sale_issue
    with _errors():
        to = sale_issue.validate_emails(json_body().get("to") or [row.lease.entity.email], "to")
        leases.send_receipt(row, to)
    return jsonify(item=receipt_payload(row), notices=[notice("Quittance envoyée.")])


# ------------------------------------------------------------------ carte des biens (lot L3)

@contextmanager
def _geo_errors():
    try:
        yield
    except geodata.GeoUnavailable as exc:
        raise ApiError("service_unavailable", exc.message, status=503) from None
    except ValueError as exc:
        raise invalid(str(exc)) from None


FRANCE = {"lat": 46.6, "lon": 2.4, "zoom": 6, "label": "France"}


@bp.route("/geo/organization")
def geo_organization():
    """Centre de la carte : adresse de la structure géocodée (BF6), sinon la France."""
    org = organization.get()
    address = " ".join(p for p in (org.address_line1, org.postal_code, org.city) if p)
    try:
        found = geodata.geocode(address)
    except geodata.GeoUnavailable:
        found = None
    if found is None:
        return jsonify(center=FRANCE)
    return jsonify(center={"lat": found["lat"], "lon": found["lon"], "zoom": 17, "label": found["label"],
                           "insee": found["insee"]})


@bp.route("/geo/parcels")
def geo_parcels():
    with _geo_errors():
        return jsonify(geodata.parcels(geodata.parse_bbox(request.args.get("bbox", ""))))


@bp.route("/geo/buildings")
def geo_buildings():
    with _geo_errors():
        return jsonify(geodata.buildings(geodata.parse_bbox(request.args.get("bbox", ""))))


@bp.route("/geo/parcel")
def geo_parcel():
    """`?lat=&lon=` : fiche Lexicon de la parcelle au point ; `?ref=17387000AH0248` : contour IGN."""
    with _geo_errors():
        if request.args.get("ref"):
            found = geodata.parcel_by_ref(request.args["ref"])
        else:
            try:
                lat, lon = float(request.args.get("lat", "")), float(request.args.get("lon", ""))
            except ValueError:
                raise ValueError("Coordonnées attendues : lat et lon.") from None
            found = geodata.parcel_at(lat, lon)
    if found is None:
        raise ApiError("not_found", "Aucune parcelle cadastrale à cet endroit.", status=404)
    return jsonify(item=found)


# ------------------------------------------------------------------ signature (lot L4)

def _signature(lease: Lease) -> LeaseSignature:
    sig = lease_signatures.current(lease)
    if sig is None:
        raise ApiError("not_found", "Ce bail n'a pas été envoyé à la signature.", status=404)
    return sig


@bp.route("/leases/<int:lease_id>/signature", methods=["POST"])
def leases_signature_send(lease_id):
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    require_integration("documenso")
    with _errors():
        sig = lease_signatures.send(lease, current_user.get_id())
    names = ", ".join(s.name for s in sig.signers)
    return jsonify(item=lease_payload(lease, True), notices=[notice(
        f"Bail envoyé à la signature : {names} reçoivent l'invitation, dans cet ordre.")])


@bp.route("/leases/<int:lease_id>/signature/refresh", methods=["POST"])
def leases_signature_refresh(lease_id):
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    require_integration("documenso")
    with _errors():
        sig = lease_signatures.refresh(_signature(lease))
    return jsonify(item=lease_payload(lease, True), notices=[notice(f"Statut : {lease_signatures.STATUS_LABELS[sig.status]}.",
                                                                   "success" if sig.status != "declined" else "warning")])


@bp.route("/leases/<int:lease_id>/signature", methods=["DELETE"])
def leases_signature_cancel(lease_id):
    lease = get_or_404(Lease, lease_id, "Bail introuvable.")
    require_integration("documenso")
    with _errors():
        lease_signatures.cancel(_signature(lease))
    return jsonify(item=lease_payload(lease, True), notices=[notice("Envoi annulé : le bail est de nouveau modifiable.")])


@bp.route("/lease-signatures/<int:signature_id>/<kind>.pdf")
def lease_signature_file(signature_id, kind):
    sig = get_or_404(LeaseSignature, signature_id, "Envoi introuvable.")
    path = lease_signatures.file_path(sig, kind) if kind in ("sent", "signed", "audit") else None
    if path is None:
        raise ApiError("not_found", "Document introuvable.", status=404)
    names = {"sent": "bail-envoye", "signed": "bail-signe", "audit": "journal-audit"}
    return send_file(path, mimetype="application/pdf", download_name=f"{names[kind]}-{sig.lease_id}.pdf")


# ------------------------------------------------------------------ révision des loyers (lot L5)

def index_payload(row: RentIndex) -> dict:
    return {"id": row.id, "code": row.code, "period": row.period, "period_label": rent_revision.label_period(row.period),
            "value": str(row.value), "source": row.source, "fetched_at": _iso(row.fetched_at)}


@bp.route("/rent-indices")
def rent_indices_list():
    rows = RentIndex.query.order_by(RentIndex.code, RentIndex.period.desc()).all()
    return jsonify(items=[index_payload(r) for r in rows], meta={
        "indexes": _options(leases.INDEXES), "insee": sorted(rent_revision.INSEE_SERIES),
        "last_fetch": _iso(rent_revision.last_fetch())})


@bp.route("/rent-indices", methods=["POST"])
def rent_indices_save():
    data = json_body()
    with _errors():
        row = rent_revision.save_value(str(data.get("code") or ""), str(data.get("period") or ""), data.get("value"))
        result = rent_revision.revise_due(fetch=False)  # une révision attendait peut-être cette valeur
    notices = [notice(f"Indice {row.code} du {rent_revision.label_period(row.period)} enregistré : {row.value}.")]
    if result["applied"]:
        notices.append(notice(f"{result['applied']} révision(s) de loyer appliquée(s)."))
    return jsonify(item=index_payload(row), notices=notices), 201


@bp.route("/rent-indices/<int:index_id>", methods=["DELETE"])
def rent_indices_delete(index_id):
    row = get_or_404(RentIndex, index_id, "Indice introuvable.")
    if row.source != "manual":
        raise ApiError("conflict", "Valeur publiée par l'INSEE : elle ne se supprime pas.", status=409)
    db.session.delete(row)
    db.session.commit()
    return jsonify(notices=[notice("Valeur supprimée.")])


@bp.route("/rent-indices/fetch", methods=["POST"])
def rent_indices_fetch():
    with _errors():
        added = rent_revision.fetch_insee()
        result = rent_revision.revise_due(fetch=False)
    notices = [notice(f"Indices de l'INSEE à jour : {added} valeur(s) nouvelle(s).")]
    if result["applied"]:
        notices.append(notice(f"{result['applied']} révision(s) de loyer appliquée(s)."))
    return jsonify(notices=notices, last_fetch=_iso(rent_revision.last_fetch()))


@bp.route("/lease-revisions/run", methods=["POST"])
def lease_revisions_run():
    with _errors():
        result = rent_revision.revise_due()
    level = "warning" if result["pending"] else "success"
    return jsonify(result=result, notices=[notice(
        f"{result['applied']} révision(s) appliquée(s), {result['pending']} en attente d'un indice.", level)])


@bp.route("/lease-revisions/<int:revision_id>/letter.pdf")
def lease_revision_letter(revision_id):
    from flask import render_template
    from weasyprint import HTML
    from app.services.lease_documents import long_date
    from app.utils.money import euros
    rev = get_or_404(LeaseRevision, revision_id, "Révision introuvable.")
    if rev.status != "applied":
        raise ApiError("conflict", "Révision en attente : pas encore de courrier.", status=409)
    lease = rev.lease
    frequency = lease.recurrence.frequency if lease.recurrence else "monthly"
    per_year = leases.PER_YEAR[frequency]
    html = render_template(
        "leases/revision_letter.html", lease={"unit_label": lease.unit_label, "kind_label": leases.KINDS.get(lease.kind, "")},
        org=organization.get(), tenant=lease.entity, rev=rev, money=euros, today=long_date(date.today()),
        effective=long_date(rev.due_date), index_name=leases.INDEXES[rev.index_code][0].lower() + leases.INDEXES[rev.index_code][1:],
        old_period=rent_revision.label_period(rev.old_period), new_period=rent_revision.label_period(rev.new_period),
        old_value=str(rev.old_value).replace(".", ","), new_value=str(rev.new_value).replace(".", ","),
        per_period=per_year > 1, frequency=FREQUENCIES[frequency].lower(),
        old_period_cents=round(rev.old_annual_cents / per_year), new_period_cents=round(rev.new_annual_cents / per_year))
    return send_file(BytesIO(HTML(string=html).write_pdf()), mimetype="application/pdf",
                     download_name=f"revision-loyer-{lease.id}-{rev.due_date}.pdf")
