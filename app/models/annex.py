from datetime import datetime

from app.extensions import db


class AnnexSection(db.Model):
    """Section de l'annexe des comptes annuels d'un exercice (lot F, F6.10) : texte HTML simple (titres, listes,
    gras), pré-rédigé par l'assistant ou saisi à la main. La validation de l'annexe est portée par l'exercice."""
    __tablename__ = "annex_sections"
    __table_args__ = (db.UniqueConstraint("fiscal_year_id", "key", name="uq_annex_sections_fy_key"),)

    id = db.Column(db.Integer, primary_key=True)
    fiscal_year_id = db.Column(db.Integer, db.ForeignKey("fiscal_years.id", ondelete="CASCADE"), nullable=False,
                               index=True)
    key = db.Column(db.String(30), nullable=False)
    body_html = db.Column(db.Text, nullable=False, default="")
    drafted_at = db.Column(db.DateTime)                 # dernière pré-rédaction par l'assistant
    edited = db.Column(db.Boolean, nullable=False, default=False)   # modifiée à la main (après une pré-rédaction)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_by_user_id = db.Column(db.Integer)          # utilisateur de la méta-base
