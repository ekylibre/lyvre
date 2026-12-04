"""Pièces justificatives jointes aux écritures (issue #3, claudedocs/besoins_microba_partie_double_pieces.md § PJ).

- **Ajout seul, tracé** : une pièce se joint à toute écriture, brouillard, validée ou d'un exercice clôturé, sans
  toucher à l'écriture ni au FEC figé (table `entry_attachments` à part). Auteur, date et empreinte SHA-256.
- **Retrait tracé** : la pièce sort de la vue courante, mais la ligne et le fichier restent ; qui, quand, motif.
- **Pièces liées** : celles de l'enregistrement d'origine (facture d'achat, décompte de coopérative, note de frais,
  facture de vente), montrées en lecture, jamais copiées.
- Fichiers rangés par le service `attachments` : `ecritures/AAAA/MM/<écriture>-<pièce>-<nom>` dans le dossier de
  l'instance ; mêmes contrôles qu'une pièce d'achat (PDF, JPEG, PNG, 10 Mo).
"""
from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path

from app.extensions import db
from app.models import EntryAttachment, FiscalYear, JournalEntry
from app.models.entry_attachment import SOURCE_UPLOAD
from app.models.journal_entry import MANAGED_SOURCES, SOURCE_CANCELLATION, SOURCE_LETTERING
from app.services import attachments
from app.services.attachments import AttachmentError

FOLDER = "ecritures"
# Écritures qui n'appellent pas de pièce : à-nouveaux, clôture, inventaire, amortissements, OD de lettrage,
# contrepassations (motivées). Elles ne sortent jamais dans le filtre « sans pièce ».
EXEMPT_SOURCES = (*MANAGED_SOURCES, SOURCE_LETTERING, SOURCE_CANCELLATION)
EXEMPT_JOURNALS = ("AN",)


class EntryAttachmentError(ValueError):
    def __init__(self, message, field=None, status=422):
        super().__init__(message)
        self.message, self.field, self.status = message, field, status


# ------------------------------------------------------------------ ajout et retrait

def add(entry: JournalEntry, body: bytes, filename: str, user_id: int | None,
        source: str = SOURCE_UPLOAD) -> EntryAttachment:
    """Joint un fichier à l'écriture ; sans commit. Même fichier déjà joint (empreinte) : EntryAttachmentError."""
    if len(body) > attachments.MAX_SIZE:
        raise EntryAttachmentError(f"{filename} : fichier trop volumineux "
                                   f"(maximum {attachments.MAX_SIZE // (1024 * 1024)} Mo).", "file")
    if not body:
        raise EntryAttachmentError(f"{filename} : fichier vide.", "file")
    kind = attachments.sniff(body[:16])
    if kind is None:
        raise EntryAttachmentError(f"{filename} : type de fichier non accepté (PDF, JPEG ou PNG).", "file")
    digest = hashlib.sha256(body).hexdigest()
    if EntryAttachment.query.filter_by(entry_id=entry.id, sha256=digest, removed_at=None).first() is not None:
        raise EntryAttachmentError(f"{filename} : pièce déjà jointe à cette écriture.", "file", 409)
    mime, ext = kind
    name = Path(filename or "").name[:200] or f"piece{ext}"
    row = EntryAttachment(entry_id=entry.id, entry_reference=entry.reference, path="", name=name, mime=mime,
                          size=len(body), sha256=digest, source=source, created_by_user_id=user_id)
    db.session.add(row)
    db.session.flush()
    day = entry.entry_date
    relative = Path(FOLDER, f"{day.year:04d}", f"{day.month:02d}",
                    f"{entry.id}-{row.id}-{attachments.safe_name(name, ext)}")
    root = attachments.instance_dir()
    target = attachments._within(root / relative, root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    row.path = relative.as_posix()
    return row


def remove(row: EntryAttachment, reason: str | None, user_id: int | None) -> EntryAttachment:
    """Retrait tracé, motif obligatoire ; le fichier est conservé. Sans commit."""
    reason = (reason or "").strip()
    if not reason:
        raise EntryAttachmentError("Motif du retrait obligatoire.", "reason")
    if row.removed:
        raise EntryAttachmentError("Pièce déjà retirée.", None, 409)
    row.removed_at, row.removed_by_user_id, row.removed_reason = datetime.utcnow(), user_id, reason[:300]
    return row


def file_path(row: EntryAttachment) -> Path | None:
    root = attachments.instance_dir()
    try:
        path = attachments._within(root / row.path, root)
    except AttachmentError:
        return None
    return path if path.is_file() else None


# ------------------------------------------------------------------ lecture

def _users(ids) -> dict[int, str]:
    from app.models import User
    ids = {i for i in ids if i}
    return {u.id: u.email for u in User.query.filter(User.id.in_(ids))} if ids else {}


def payload(row: EntryAttachment, users: dict[int, str]) -> dict:
    return {"id": row.id, "name": row.name, "mime": row.mime, "size": row.size, "sha256": row.sha256,
            "source": row.source, "created_at": row.created_at.isoformat(timespec="seconds"),
            "created_by": users.get(row.created_by_user_id),
            "removed": row.removed,
            "removed_at": row.removed_at.isoformat(timespec="seconds") if row.removed_at else None,
            "removed_by": users.get(row.removed_by_user_id), "removed_reason": row.removed_reason,
            "url": f"/api/v1/entries/{row.entry_id}/attachments/{row.id}/file"}


def listing(entry: JournalEntry, include_removed: bool = False) -> list[dict]:
    query = EntryAttachment.query.filter_by(entry_id=entry.id)
    if not include_removed:
        query = query.filter(EntryAttachment.removed_at.is_(None))
    rows = query.order_by(EntryAttachment.id).all()
    users = _users([r.created_by_user_id for r in rows] + [r.removed_by_user_id for r in rows])
    return [payload(r, users) for r in rows]


def linked(entry: JournalEntry) -> list[dict]:
    """Pièces de l'enregistrement d'origine de l'écriture, en lecture (PJ5)."""
    from app.models import AssociateExpense, CoopStatement, Purchase, Sale
    out = []
    for p in Purchase.query.filter(Purchase.journal_entry_id == entry.id, Purchase.attachment_path.isnot(None)):
        out.append({"origin": f"Facture d'achat {p.invoice_number or p.id}", "name": p.attachment_name or "pièce",
                    "url": f"/purchases/{p.id}/attachment", "origin_url": f"/purchases/{p.id}"})
    for c in CoopStatement.query.filter(CoopStatement.journal_entry_id == entry.id,
                                        CoopStatement.attachment_path.isnot(None)):
        out.append({"origin": f"Décompte {c.number}", "name": c.attachment_name or "pièce",
                    "url": f"/api/v1/coop-statements/{c.id}/attachment", "origin_url": "/sales/coop-statements"})
    for x in AssociateExpense.query.filter(AssociateExpense.journal_entry_id == entry.id,
                                           AssociateExpense.attachment_path.isnot(None)):
        out.append({"origin": "Note de frais", "name": x.attachment_name or "pièce",
                    "url": f"/api/v1/associate-expenses/{x.id}/attachment", "origin_url": "/associate-expenses/"})
    for s in Sale.query.filter(Sale.journal_entry_id == entry.id, Sale.pdf_path.isnot(None)):
        out.append({"origin": f"Pièce de vente {s.number or s.id}", "name": f"{s.number or s.id}.pdf",
                    "url": f"/api/v1/sales/{s.id}/pdf", "origin_url": f"/sales/{s.id}"})
    return out


def counts(entry_ids) -> dict[int, int]:
    """Nombre de pièces (jointes, non retirées) par écriture."""
    ids = list(entry_ids)
    if not ids:
        return {}
    rows = (db.session.query(EntryAttachment.entry_id, db.func.count(EntryAttachment.id))
            .filter(EntryAttachment.entry_id.in_(ids), EntryAttachment.removed_at.is_(None))
            .group_by(EntryAttachment.entry_id))
    return dict(rows)


def exempt(entry: JournalEntry) -> bool:
    return entry.source in EXEMPT_SOURCES or (entry.journal is not None and entry.journal.code in EXEMPT_JOURNALS)


def without_piece(query):
    """Filtre « sans pièce » (PJ6) : ni pièce jointe, ni pièce liée, hors écritures qui n'en appellent pas."""
    from app.models import AssociateExpense, CoopStatement, Journal, Purchase, Sale
    entry_id = JournalEntry.id
    attached = db.exists().where(EntryAttachment.entry_id == entry_id, EntryAttachment.removed_at.is_(None))
    purchase = db.exists().where(Purchase.journal_entry_id == entry_id, Purchase.attachment_path.isnot(None))
    coop = db.exists().where(CoopStatement.journal_entry_id == entry_id, CoopStatement.attachment_path.isnot(None))
    expense = db.exists().where(AssociateExpense.journal_entry_id == entry_id,
                                AssociateExpense.attachment_path.isnot(None))
    sale = db.exists().where(Sale.journal_entry_id == entry_id, Sale.pdf_path.isnot(None))
    exempt_journal = db.exists().where(Journal.id == JournalEntry.journal_id, Journal.code.in_(EXEMPT_JOURNALS))
    return query.filter(~attached, ~purchase, ~coop, ~expense, ~sale, ~exempt_journal,
                        JournalEntry.source.notin_(EXEMPT_SOURCES))


def for_fiscal_year(fy: FiscalYear) -> list[EntryAttachment]:
    """Pièces jointes (non retirées) des écritures de l'exercice, par journal, numéro de pièce et date."""
    from app.models import Journal
    return (EntryAttachment.query.join(JournalEntry, JournalEntry.id == EntryAttachment.entry_id)
            .join(Journal, Journal.id == JournalEntry.journal_id)
            .filter(JournalEntry.fiscal_year_id == fy.id, EntryAttachment.removed_at.is_(None))
            .order_by(Journal.code, JournalEntry.reference, JournalEntry.entry_date, EntryAttachment.id).all())
