from datetime import datetime

from app.extensions import db


class Loan(db.Model):
    """Emprunt (F7, claudedocs/design_emprunts.md) : fiche et tableau d'amortissement (`installments`), calculé
    ou importé du tableau de la banque."""
    __tablename__ = "loans"

    id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(200), nullable=False)
    lender = db.Column(db.String(200))
    number = db.Column(db.String(60))
    principal_cents = db.Column(db.Integer, nullable=False)
    rate_percent = db.Column(db.Numeric(7, 4), nullable=False, default=0)
    period = db.Column(db.String(10), nullable=False, default="month")       # month | quarter | semester | year
    duration_periods = db.Column(db.Integer, nullable=False)                 # échéances, différé compris
    start_date = db.Column(db.Date, nullable=False)                          # déblocage
    first_due_date = db.Column(db.Date)
    deferral_periods = db.Column(db.Integer, nullable=False, default=0)
    deferral_kind = db.Column(db.String(10), nullable=False, default="partial")   # partial | total
    method = db.Column(db.String(10), nullable=False, default="annuity")          # annuity | linear
    insurance_rate_percent = db.Column(db.Numeric(7, 4))
    insurance_cents = db.Column(db.Integer)                                  # par échéance (prime sur le tableau)
    account_id = db.Column(db.Integer, db.ForeignKey("accounts.id", ondelete="RESTRICT"), nullable=False)
    interest_account_id = db.Column(db.Integer, db.ForeignKey("accounts.id", ondelete="SET NULL"))
    insurance_account_id = db.Column(db.Integer, db.ForeignKey("accounts.id", ondelete="SET NULL"))
    schedule_source = db.Column(db.String(10), nullable=False, default="computed")  # computed | bank | ekylibre
    source_ref = db.Column(db.String(60))                                    # emprunt d'origine (reprise Ekylibre)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    account = db.relationship("Account", foreign_keys=[account_id])
    interest_account = db.relationship("Account", foreign_keys=[interest_account_id])
    insurance_account = db.relationship("Account", foreign_keys=[insurance_account_id])
    installments = db.relationship("LoanInstallment", backref="loan", cascade="all, delete-orphan",
                                   order_by="LoanInstallment.position")


class LoanInstallment(db.Model):
    __tablename__ = "loan_installments"

    id = db.Column(db.Integer, primary_key=True)
    loan_id = db.Column(db.Integer, db.ForeignKey("loans.id", ondelete="CASCADE"), nullable=False, index=True)
    position = db.Column(db.Integer, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    principal_cents = db.Column(db.Integer, nullable=False, default=0)
    interest_cents = db.Column(db.Integer, nullable=False, default=0)
    insurance_cents = db.Column(db.Integer, nullable=False, default=0)
    remaining_cents = db.Column(db.Integer, nullable=False, default=0)       # capital restant dû après l'échéance

    @property
    def total_cents(self) -> int:
        return self.principal_cents + self.interest_cents + self.insurance_cents
