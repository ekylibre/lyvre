from datetime import datetime, timedelta

from sqlalchemy import event
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

from app.extensions import db

FY_OPEN = "open"
FY_PROVISIONAL = "provisional"
FY_CLOSED = "closed"
FY_STATUSES = (FY_OPEN, FY_PROVISIONAL, FY_CLOSED)
FY_STATUS_LABELS = {FY_OPEN: "Ouvert", FY_PROVISIONAL: "Clôture provisoire", FY_CLOSED: "Clôturé"}


class FiscalYear(db.Model):
    __tablename__ = "fiscal_years"

    id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(50), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    # Verrou lu par tous les contrôles d'écriture : vrai dès la clôture provisoire.
    # Tenu à jour avec `status` (voir _sync_status_and_lock).
    closed = db.Column(db.Boolean, default=False, nullable=False)
    status = db.Column(db.String(12), nullable=False, default=FY_OPEN, server_default=FY_OPEN)
    provisional_at = db.Column(db.DateTime)
    closed_at = db.Column(db.DateTime)              # clôture définitive (irréversible)
    closed_by_user_id = db.Column(db.Integer)       # utilisateur de la méta-base
    fec_sha256 = db.Column(db.String(64))           # FEC figé à la clôture définitive
    fec_path = db.Column(db.String(300))
    # Plaquette des comptes annuels figée après la clôture définitive (lot E, F6.9) : comme le FEC.
    plaquette_path = db.Column(db.String(300))
    plaquette_sha256 = db.Column(db.String(64))
    plaquette_archived_at = db.Column(db.DateTime)
    plaquette_options = db.Column(db.String(200))    # pages optionnelles incluses (« balance,grand-livre »)
    # Annexe (lot F, F6.10) : validée, figée ; la rouvrir est impossible une fois la plaquette archivée.
    annex_validated_at = db.Column(db.DateTime)
    annex_validated_by_user_id = db.Column(db.Integer)
    allocation_decided_on = db.Column(db.Date)      # affectation du résultat (AG / associés)
    allocation_body = db.Column(db.String(100))
    # Assujetti à la TVA : TVA des achats en 44566 ; sinon incluse dans la charge.
    vat_liable = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    # Prestations de services : TVA exigible à l'encaissement (vrai, cas général) ou d'après les débits.
    vat_on_receipts = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    # Lot F2 : aucune écriture ne se crée, ne se modifie ni ne se supprime à une date ≤ `locked_until`
    # (garde des écritures) ; la clôture provisoire la porte au dernier jour (`lock_before_close` :
    # date à rétablir à la réouverture).
    locked_until = db.Column(db.Date)
    # Lot T3 : déclaration de TVA de l'exercice (`monthly` : CA3 mensuelle ; nul : aucune dans Lyvre).
    vat_period = db.Column(db.String(10))
    egalim_contract = db.Column(db.Boolean)   # AG6.d : contrat pluriannuel EGALIM en cours à la clôture (art. 73 A)
    # Lot AG2.c : acomptes du RSA (3525 bis) sans CA12A précédente dans Lyvre : TVA due l'année précédente
    # (ligne 23) et TVA sur immobilisations qu'elle a déduite (ligne 17), saisies ; nulles : nouvel assujetti.
    vat_reference_cents = db.Column(db.Integer)
    vat_reference_assets_cents = db.Column(db.Integer)
    lock_before_close = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    entries = db.relationship("JournalEntry", back_populates="fiscal_year", lazy="dynamic")

    @property
    def first_open_date(self):
        """Première date où l'on peut écrire (None : exercice entièrement verrouillé)."""
        if self.locked_until is None:
            return self.start_date
        following = self.locked_until + timedelta(days=1)
        return following if following <= self.end_date else None

    @property
    def status_label(self):
        return FY_STATUS_LABELS.get(self.status, self.status)

    @property
    def is_final(self):
        return self.status == FY_CLOSED

    def __repr__(self):
        return f"<FiscalYear {self.label} {self.status}>"


@event.listens_for(Session, "before_flush")
def _sync_status_and_lock(session, flush_context, instances):
    """`status` et `closed` restent cohérents, quel que soit le champ modifié : statut changé →
    verrou recalculé ; verrou seul changé (ancien code, tests) → statut déduit."""
    for obj in list(session.new) + list(session.dirty):
        if not isinstance(obj, FiscalYear):
            continue
        attrs = sa_inspect(obj).attrs
        if obj.status is not None and attrs.status.history.has_changes():
            obj.closed = obj.status != FY_OPEN
        elif attrs.closed.history.has_changes() or obj.status is None:
            obj.status = FY_PROVISIONAL if obj.closed else FY_OPEN
        if obj.status != FY_OPEN and obj.provisional_at is None:
            obj.provisional_at = datetime.utcnow()
