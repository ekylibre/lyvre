"""ALTCHA sur la connexion de la démonstration (app/demo_altcha.py) : défi, vérification, rejeu, expiration."""
import base64
import json
import re
import time

import smtplib

import pytest
import requests
from altcha import Challenge, Payload, solve_challenge

from app import demo_altcha
from app.extensions import db
from app.models import User

SECRET = "s" * 32


@pytest.fixture(autouse=True)
def altcha_env(monkeypatch):
    monkeypatch.setenv("LYVRE_DEMO", "1")
    monkeypatch.setenv("LYVRE_DEMO_ALTCHA_SECRET", SECRET)
    monkeypatch.setenv("LYVRE_DEMO_ALTCHA_COST", "10")   # calcul rapide dans les tests
    demo_altcha.reset_registry()
    yield
    demo_altcha.reset_registry()


@pytest.fixture()
def app_env(monkeypatch):
    """Mode démonstration avant la création de l'application (tests/conftest.py) ; le blocage réseau
    qu'il installe est retiré à la fin du test."""
    monkeypatch.setenv("LYVRE_DEMO", "1")
    monkeypatch.setenv("LYVRE_DEMO_ALTCHA_SECRET", SECRET)
    monkeypatch.delenv("DEMO_ALLOWED_HOSTS", raising=False)
    monkeypatch.setattr(requests.Session, "send", requests.Session.send)
    monkeypatch.setattr(smtplib.SMTP, "connect", smtplib.SMTP.connect)


def solved(challenge: dict | None = None) -> str:
    c = Challenge.from_dict(challenge or demo_altcha.challenge())
    solution = solve_challenge(c)
    assert solution is not None
    return Payload(c, solution).to_base64()


def test_actif_seulement_en_demo_avec_un_secret_assez_long(monkeypatch):
    assert demo_altcha.enabled()
    monkeypatch.setenv("LYVRE_DEMO_ALTCHA_SECRET", "court")
    assert not demo_altcha.enabled()
    monkeypatch.setenv("LYVRE_DEMO_ALTCHA_SECRET", SECRET)
    monkeypatch.delenv("LYVRE_DEMO")
    assert not demo_altcha.enabled()


def test_defi_signe_pbkdf2_expire_a_20_minutes():
    now = time.time()
    c = demo_altcha.challenge(now)
    assert c["signature"]
    assert c["parameters"]["algorithm"] == "PBKDF2/SHA-256"
    assert c["parameters"]["cost"] == 10
    assert c["parameters"]["expiresAt"] == int(now + 20 * 60)


def test_solution_valide_acceptee_une_fois_puis_refusee():
    payload = solved()
    assert demo_altcha.verify(payload) == "ok"
    assert demo_altcha.verify(payload) == "replayed"


def test_absente_illisible_trafiquee_ou_autre_secret_refusee(monkeypatch):
    assert demo_altcha.verify(None) == "missing"
    assert demo_altcha.verify("") == "missing"
    assert demo_altcha.verify("pas du base64 json") == "invalid"
    assert demo_altcha.verify("x" * 9000) == "invalid"
    data = json.loads(base64.b64decode(solved()))
    data["challenge"]["parameters"]["cost"] = 1
    assert demo_altcha.verify(base64.b64encode(json.dumps(data).encode()).decode()) == "invalid"
    del data["challenge"]["signature"]
    assert demo_altcha.verify(base64.b64encode(json.dumps(data).encode()).decode()) == "invalid"
    other = solved()
    monkeypatch.setenv("LYVRE_DEMO_ALTCHA_SECRET", "t" * 32)
    assert demo_altcha.verify(other) == "invalid"


def test_defi_expire_refuse(monkeypatch):
    payload = solved(demo_altcha.challenge(time.time() - 21 * 60))
    assert demo_altcha.verify(payload) == "expired"


def _visitor():
    user = User(email="demo@ekylibre.org", is_admin=False)
    user.set_password("demo-gaec-joulin")
    db.session.add(user)
    db.session.commit()


def _login(client, altcha=None, password="demo-gaec-joulin"):
    body = {"email": "demo@ekylibre.org", "password": password}
    if altcha is not None:
        body["altcha"] = altcha
    return client.post("/api/v1/session/login", json=body)


def test_route_du_defi_et_page_de_connexion(app):
    client = app.test_client()
    resp = client.get("/api/v1/demo/altcha")
    assert resp.status_code == 200
    assert resp.headers["Cache-Control"] == "no-store"
    assert resp.get_json()["parameters"]["algorithm"] == "PBKDF2/SHA-256"
    assert 'data-altcha="1"' in client.get("/login").get_data(as_text=True)


def test_connexion_sans_preuve_ou_fausse_refusee_avant_le_compte(app):
    _visitor()
    client = app.test_client()
    resp = _login(client)
    assert resp.status_code == 403
    error = resp.get_json()["error"]
    assert (error["code"], error["reason"]) == ("demo_altcha", "missing")
    assert _login(client, "Zm9v").get_json()["error"]["reason"] == "invalid"
    # Compte inconnu : même refus, la preuve passe avant la recherche du compte.
    assert client.post("/api/v1/session/login", json={"email": "x@y.z", "password": "p"}).status_code == 403


def test_connexion_avec_preuve_valide_une_seule_fois(app):
    _visitor()
    client = app.test_client()
    payload = solved(client.get("/api/v1/demo/altcha").get_json())
    assert _login(client, payload).status_code == 200
    second = _login(app.test_client(), payload)
    assert second.status_code == 403
    assert second.get_json()["error"]["reason"] == "replayed"


def test_mot_de_passe_faux_avec_preuve_valide_422(app):
    _visitor()
    client = app.test_client()
    resp = _login(client, solved(client.get("/api/v1/demo/altcha").get_json()), password="faux")
    assert resp.status_code == 422


def test_sans_secret_ni_demo_connexion_inchangee(monkeypatch):
    monkeypatch.delenv("LYVRE_DEMO_ALTCHA_SECRET")
    from app import create_app
    other = create_app("development")
    assert other.config["LYVRE_DEMO_ALTCHA"] is False
    assert other.test_client().get("/api/v1/demo/altcha").status_code == 404
    assert 'data-altcha=""' in other.test_client().get("/login").get_data(as_text=True)


def test_client_interne_dispense_un_en_tete_ne_l_imite_pas(app):
    """Chargements de la démo (demo_seed.py, demo_load.py) : client dans le processus, sans preuve. Une
    requête HTTP ne peut pas poser la clé d'environnement (ses en-têtes arrivent en HTTP_*)."""
    _visitor()
    internal = demo_altcha.internal_client(app)
    token = re.search(r'name="csrf-token" content="([^"]+)"', internal.get("/login").get_data(as_text=True)).group(1)
    resp = internal.post("/api/v1/session/login", json={"email": "demo@ekylibre.org", "password": "demo-gaec-joulin"},
                         headers={"X-CSRFToken": token})
    assert resp.status_code == 200
    outside = app.test_client()
    resp = outside.post("/api/v1/session/login", json={"email": "demo@ekylibre.org", "password": "demo-gaec-joulin"},
                        headers={demo_altcha.INTERNAL_CLIENT: "True", "X-CSRFToken": token})
    assert resp.status_code == 403
