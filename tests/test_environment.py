"""APP_ENVIRONMENT (app/environment.py) : recette ou production, vérifié au démarrage (conception du staging, C-6)."""
import sys

import pytest

import app.config  # noqa: F401  (charge le module ; `app.config` désigne ensuite le dictionnaire réexporté)
from app import create_app
from app.environment import EnvironmentMismatch, check, help_url, session_info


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


@pytest.mark.parametrize("value,expected", [
    ("mailto:support-staging@ekylibre.com", "mailto:support-staging@ekylibre.com"),
    ("https://support.ekylibre.farm/#customer_ticket_new", "https://support.ekylibre.farm/#customer_ticket_new"),
    ("http://support.ekylibre.farm/", None),
    ("javascript:alert(1)", None),
    ("mailto:pas une adresse", None),
    ("https://", None),
    ("", None),
    (None, None),
])
def test_lien_d_aide_de_la_recette(value, expected):
    assert help_url(value) == expected


def test_recette_avec_lien_d_aide(monkeypatch):
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")
    monkeypatch.setenv("ZAMMAD_HELP_URL", "mailto:support-staging@ekylibre.com")
    monkeypatch.setattr(sys.modules["app.config"].Config, "MAIL_DEFAULT_SENDER", "noreply@ekylibre-dev.com")
    application = create_app("development")
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    assert session_info(application) == {"name": "staging", "help_url": "mailto:support-staging@ekylibre.com"}
    with application.test_client() as client:
        html = client.get("/login").get_data(as_text=True)
    assert 'data-help-url="mailto:support-staging@ekylibre.com"' in html


def test_aide_en_production(monkeypatch):
    """Production de la plateforme : lien et formulaire d'aide affichés, sans mention de la recette."""
    monkeypatch.setenv("APP_ENVIRONMENT", "production")
    monkeypatch.setenv("ZAMMAD_HELP_URL", "mailto:support@ekylibre.com")
    monkeypatch.setenv("BILLING_SUPPORT_URL", "http://billing:8000")
    monkeypatch.setenv("BILLING_SUPPORT_API_KEY", "sk_live_cle")
    application = create_app("development")
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    assert session_info(application) == {"name": "production", "help_url": "mailto:support@ekylibre.com",
                                         "support": "form"}
    with application.test_client() as client:
        html = client.get("/login").get_data(as_text=True)
    assert 'name="lyvre-environment" content="production"' in html
    assert 'data-help-url="mailto:support@ekylibre.com"' in html and 'data-support="form"' in html
    assert "Recette" not in html


@pytest.mark.parametrize("environment,key", [("staging", "sk_live_cle"), ("production", "sk_test_cle")])
def test_cle_du_formulaire_de_l_autre_mode_refusee(monkeypatch, environment, key):
    """Billing choisit son mode au préfixe de la clé : une clé de l'autre mode n'est jamais acceptée."""
    monkeypatch.setenv("APP_ENVIRONMENT", environment)
    monkeypatch.setenv("BILLING_SUPPORT_API_KEY", key)
    if environment == "staging":
        monkeypatch.setattr(sys.modules["app.config"].Config, "MAIL_DEFAULT_SENDER", "noreply@ekylibre-dev.com")
    with pytest.raises(EnvironmentMismatch, match="BILLING_SUPPORT_API_KEY"):
        create_app("development")


def test_formulaire_d_aide_de_la_recette(monkeypatch):
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")
    monkeypatch.setenv("ZAMMAD_HELP_URL", "mailto:support-staging@ekylibre.com")
    monkeypatch.setenv("BILLING_SUPPORT_URL", "http://billing:8000/")
    monkeypatch.setenv("BILLING_SUPPORT_API_KEY", "cle")
    monkeypatch.setattr(sys.modules["app.config"].Config, "MAIL_DEFAULT_SENDER", "noreply@ekylibre-dev.com")
    application = create_app("development")
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    assert application.config["BILLING_SUPPORT_URL"] == "http://billing:8000"
    assert session_info(application) == {"name": "staging", "help_url": "mailto:support-staging@ekylibre.com",
                                         "support": "form"}
    with application.test_client() as client:
        html = client.get("/login").get_data(as_text=True)
    assert 'data-support="form"' in html


@pytest.mark.parametrize("url,key", [("", "cle"), ("http://billing:8000", ""), ("ftp://billing", "cle")])
def test_formulaire_d_aide_incomplet(monkeypatch, url, key):
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")
    monkeypatch.setenv("BILLING_SUPPORT_URL", url)
    monkeypatch.setenv("BILLING_SUPPORT_API_KEY", key)
    monkeypatch.setattr(sys.modules["app.config"].Config, "MAIL_DEFAULT_SENDER", "noreply@ekylibre-dev.com")
    application = create_app("development")
    assert session_info(application) == {"name": "staging"}
    with application.test_client() as client:
        assert "data-support" not in client.get("/login").get_data(as_text=True)


def test_aide_en_installation_libre_si_configuree(monkeypatch):
    """Sans APP_ENVIRONMENT, l'aide n'apparaît que si elle est réglée ; pas de bandeau « Recette »."""
    monkeypatch.setenv("ZAMMAD_HELP_URL", "https://support.exemple.org/")
    application = create_app("development")
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    assert session_info(application) == {"name": None, "help_url": "https://support.exemple.org/"}
    with application.test_client() as client:
        html = client.get("/login").get_data(as_text=True)
    assert 'name="lyvre-environment" content=""' in html and "Lyvre — Recette" not in html
