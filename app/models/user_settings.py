"""Réglages d'un utilisateur pour une structure (lot TB1, design_tableau_de_bord_parametrable.md § 3.1), dans la
base de l'instance : ils suivent la structure (sauvegarde, restauration, transfert staging → production).

`user_id` désigne l'utilisateur de la méta-base (sans clé étrangère, comme `agenda_subscriptions`) ; `user_email`
sert à le reconnaître après une restauration sur une autre plateforme (règle dans app/services/user_settings.py).
Les colonnes JSON sont du texte : `dashboard` nul = tableau par défaut.
"""
from datetime import datetime

from app.extensions import db


class UserSettings(db.Model):
    __tablename__ = "user_settings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, unique=True)   # utilisateur de la méta-base
    user_email = db.Column(db.String(255), nullable=False)
    dashboard = db.Column(db.Text)                                 # JSON {version, cells} ; nul : défaut
    nav_favorites = db.Column(db.Text, nullable=False, default="[]", server_default="[]")
    calculator_inputs = db.Column(db.Text, nullable=False, default="{}", server_default="{}")
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
