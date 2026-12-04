"""Pièce justificative jointe à une écriture (issue #3, claudedocs/besoins_microba_partie_double_pieces.md § PJ).

Table à part : joindre ou retirer une pièce ne touche ni l'écriture, ni ses lignes, ni sa validation, ni le FEC
figé (PCG art. 921-3). Une pièce retirée reste en base et sur le disque ; le retrait est tracé (qui, quand, motif).
"""
from datetime import datetime

from app.extensions import db

SOURCE_UPLOAD = "upload"          # déposée sur la fiche de l'écriture
SOURCE_FEC_ARCHIVE = "fec_archive"  # archive « FEC + pièces » de la reprise d'historique
SOURCE_BULK = "bulk"              # dépôt groupé, apparié par PieceRef


class EntryAttachment(db.Model):
    __tablename__ = "entry_attachments"

    id = db.Column(db.Integer, primary_key=True)
    # Écriture supprimée (brouillard) : la pièce reste, avec la référence de l'écriture.
    entry_id = db.Column(db.Integer, db.ForeignKey("journal_entries.id", ondelete="SET NULL"), index=True)
    entry_reference = db.Column(db.String(50))
    path = db.Column(db.String(300), nullable=False)       # relatif au dossier de l'instance
    name = db.Column(db.String(200), nullable=False)
    mime = db.Column(db.String(60), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    sha256 = db.Column(db.String(64), nullable=False)
    source = db.Column(db.String(20), nullable=False, default=SOURCE_UPLOAD)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by_user_id = db.Column(db.Integer)
    removed_at = db.Column(db.DateTime)
    removed_by_user_id = db.Column(db.Integer)
    removed_reason = db.Column(db.String(300))

    entry = db.relationship("JournalEntry")

    @property
    def removed(self) -> bool:
        return self.removed_at is not None

    def __repr__(self):
        return f"<EntryAttachment {self.id} {self.name}>"
