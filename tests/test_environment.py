"""APP_ENVIRONMENT (app/environment.py) : recette ou production, vérifié au démarrage (conception du staging, C-6)."""
import sys

import pytest

import app.config  # noqa: F401  (charge le module ; `app.config` désigne ensuite le dictionnaire réexporté)
from app import create_app
from app.environment import EnvironmentMismatch, check, session_info


@pytest.mark.parametrize("value", ["", "  ", None])
def test_installation_libre(value):
    assert check(value, "noreply@example.org") == ""


def test_recette_avec_expediteur_de_recette():
    assert check("staging", "Lyvre <noreply@ekylibre-dev.com>") == "staging"
    assert check(" Staging ", "noreply@EKYLIBRE-DEV.COM") == "staging"


def test_recette_sans_expediteur_configure():
    """Pas de serveur d'envoi : rien à vérifier (les e-mails ne partent pas)."""
    assert check("staging", "") == "staging"


def test_recette_refuse_un_expediteur_de_production():
    with pytest.raises(EnvironmentMismatch, match="ekylibre-dev.com"):
        check("staging", "noreply@ekylibre.farm")


def test_production_refuse_un_expediteur_de_recette():
    with pytest.raises(EnvironmentMismatch, match="ne peut pas"):
        check("production", "noreply@ekylibre-dev.com")


def test_production():
    assert check("production", "noreply@ekylibre.farm") == "production"


@pytest.mark.parametrize("value", ["prod", "stagging", "recette", "dev"])
def test_valeur_inconnue_refusee(value):
    with pytest.raises(EnvironmentMismatch, match="inconnu"):
        check(value, "")


def test_l_application_ne_demarre_pas_si_incoherente(monkeypatch):
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")  # conftest : MAIL_DEFAULT_SENDER en example.org
    with pytest.raises(EnvironmentMismatch):
        create_app("development")


@pytest.fixture()
def staging_app(monkeypatch):
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")
    monkeypatch.setattr(sys.modules["app.config"].Config, "MAIL_DEFAULT_SENDER", "noreply@ekylibre-dev.com")
    application = create_app("development")
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    return application


def test_session_de_recette(staging_app):
    assert staging_app.config["APP_ENVIRONMENT"] == "staging"
    assert session_info(staging_app) == {"name": "staging"}


def test_session_hors_recette(app):
    assert app.config["APP_ENVIRONMENT"] == ""
    assert session_info(app) is None


def test_page_de_recette_marquee(staging_app):
    with staging_app.test_client() as client:
        html = client.get("/login").get_data(as_text=True)
    assert 'name="lyvre-environment" content="staging"' in html
    assert "Lyvre — Recette" in html


def test_page_hors_recette_sans_marque(client):
    html = client.get("/login").get_data(as_text=True)
    assert "lyvre-environment" not in html
