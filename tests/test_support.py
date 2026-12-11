"""Formulaire d'aide (app/api/support.py, recette et production) : ticket Zammad créé par billing."""
import uuid

import pytest
import requests

from app.api import support
from app.extensions import db
from app.models import Instance, User
from app.models.provisioning import OidcIdentity, ProvisioningAccount

ISSUER = "https://id.ekylibre.farm/realms/ekylibre-dev"
FARM = "0b5e1c9a-7f3d-4c2e-9a11-2f6d8e4b7c10"
URL = "/api/v1/support/tickets"


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body

    def json(self):
        if self._body is None:
            raise ValueError("pas de JSON")
        return self._body


class Calls(list):
    reply: object = None


@pytest.fixture()
def calls(monkeypatch):
    """Appels faits à billing ; réponse 201 par défaut, remplaçable par ``calls.reply``."""
    record = Calls()
    record.reply = FakeResponse(201, {"ticket_id": 7, "ticket_number": "31007"})

    def fake_post(url, key, payload):
        record.append({"url": url, "key": key, "payload": payload})
        reply = record.reply
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setitem(support.deps, "post", fake_post)
    return record


@pytest.fixture()
def staging(app, monkeypatch):
    monkeypatch.setenv("OIDC_ISSUER", ISSUER)
    app.config.update(APP_ENVIRONMENT="staging", HELP_URL="mailto:support-staging@ekylibre.com",
                      BILLING_SUPPORT_URL="https://billing.test", BILLING_SUPPORT_API_KEY="cle-secrete",
                      APP_BASE_URL="https://lyvre.ekylibre-dev.com")
    return app


@pytest.fixture()
def client(staging, login_as):
    """Utilisateur connecté par son compte Ekylibre, sur une instance provisionnée par billing."""
    client = login_as()
    user = db.session.query(User).filter_by(email="user@example.org").one()
    inst = db.session.query(Instance).filter_by(slug="test").one()
    db.session.add(OidcIdentity(user_id=user.id, issuer=ISSUER, sub="sub-123"))
    db.session.add(ProvisioningAccount(instance_id=inst.id, farm_id=FARM, idempotency_key="k-1",
                                       holder_issuer=ISSUER, holder_sub="sub-123"))
    db.session.commit()
    return client


def body(**over):
    return {"subject": "Import FEC", "message": "L'import échoue.", "request_id": str(uuid.uuid4()),
            "page_url": "https://lyvre.ekylibre-dev.com/imports", **over}


def test_ticket_cree_avec_l_identite_et_la_ferme_du_serveur(client, calls):
    payload = body(issuer="pirate", sub="autre", farm_id="autre", app="fourmy", instance_url="https://x")
    response = client.post(URL, json=payload, headers={"User-Agent": "Navigateur/1.0"})
    assert response.status_code == 201
    assert response.get_json() == {"ticket_number": "31007"}
    [call] = calls
    assert call["url"] == f"https://billing.test/internal/support/farms/{FARM}/tickets"
    assert call["key"] == "cle-secrete"
    assert call["payload"] == {
        "issuer": ISSUER, "sub": "sub-123", "app": "lyvre", "instance_url": "https://lyvre.ekylibre-dev.com/",
        "subject": "Import FEC", "message": "L'import échoue.", "request_id": payload["request_id"],
        "page_url": "https://lyvre.ekylibre-dev.com/imports", "user_agent": "Navigateur/1.0",
    }


def test_refus_sans_session(staging, calls):
    response = staging.test_client().post(URL, json=body())
    assert response.status_code == 401
    assert calls == []


def test_ouvert_en_production(client, calls, staging):
    staging.config["APP_ENVIRONMENT"] = "production"
    assert client.post(URL, json=body()).status_code == 201
    assert len(calls) == 1


def test_introuvable_sans_aide_configuree(client, calls, staging):
    """Installation autonome sans réglage : ni formulaire ni lien d'aide, la route n'existe pas."""
    staging.config.update(APP_ENVIRONMENT="", HELP_URL=None, BILLING_SUPPORT_URL=None, BILLING_SUPPORT_API_KEY="")
    assert client.post(URL, json=body()).status_code == 404
    assert calls == []


def test_indisponible_sans_configuration(client, calls, staging):
    staging.config["BILLING_SUPPORT_API_KEY"] = ""
    response = client.post(URL, json=body())
    assert response.status_code == 503
    assert response.get_json()["error"]["help_url"] == "mailto:support-staging@ekylibre.com"
    assert calls == []


@pytest.mark.parametrize("over,field", [
    ({"subject": "  "}, "subject"),
    ({"subject": "x" * 151}, "subject"),
    ({"message": ""}, "message"),
    ({"message": "x" * 5001}, "message"),
    ({"request_id": "pas-un-uuid"}, "request_id"),
    ({"request_id": "6ba7b810-9dad-11d1-80b4-00c04fd430c8"}, "request_id"),   # UUID v1
    ({"page_url": "javascript:alert(1)"}, "page_url"),
])
def test_validation(client, calls, over, field):
    response = client.post(URL, json=body(**over))
    assert response.status_code == 422
    assert field in response.get_json()["error"]["fields"]
    assert calls == []


def test_page_url_facultative(client, calls):
    payload = body()
    del payload["page_url"]
    assert client.post(URL, json=payload).status_code == 201
    assert "page_url" not in calls[0]["payload"]


def test_compte_sans_identite_ekylibre(client, calls):
    db.session.query(OidcIdentity).delete()
    db.session.commit()
    response = client.post(URL, json=body())
    assert response.status_code == 403
    assert response.get_json()["error"]["help_url"] == "mailto:support-staging@ekylibre.com"
    assert calls == []


def test_instance_hors_plateforme(client, calls):
    db.session.query(ProvisioningAccount).delete()
    db.session.commit()
    assert client.post(URL, json=body()).status_code == 403
    assert calls == []


@pytest.mark.parametrize("billing,expected,code", [
    (403, 403, "support_forbidden"),
    (404, 403, "support_forbidden"),
    (409, 409, "support_not_ready"),
    (422, 422, "validation_error"),
    (429, 429, "too_many_requests"),
    (401, 503, "support_unavailable"),
    (500, 503, "support_unavailable"),
    (503, 503, "support_unavailable"),
])
def test_erreurs_de_billing(client, calls, billing, expected, code):
    calls.reply = FakeResponse(billing, {"detail": "x"})
    response = client.post(URL, json=body())
    assert response.status_code == expected
    assert response.get_json()["error"]["code"] == code


def test_billing_injoignable(client, calls):
    calls.reply = requests.ConnectionError("refusé")
    response = client.post(URL, json=body())
    assert response.status_code == 503
    assert response.get_json()["error"]["help_url"] == "mailto:support-staging@ekylibre.com"


def test_reponse_illisible(client, calls):
    calls.reply = FakeResponse(201, None)
    assert client.post(URL, json=body()).status_code == 503


def test_ni_cle_ni_message_dans_le_journal(client, calls, caplog):
    calls.reply = requests.Timeout("cle-secrete")
    client.post(URL, json=body(message="Message confidentiel"))
    calls.reply = FakeResponse(500)
    client.post(URL, json=body(message="Message confidentiel"))
    assert "cle-secrete" not in caplog.text
    assert "confidentiel" not in caplog.text


@pytest.mark.parametrize("role", ["accountant", "delivery"])
def test_ouvert_a_l_expert_comptable_et_au_livreur(staging, login_as, calls, role):
    client = login_as(role=role)
    user = db.session.query(User).filter_by(email="user@example.org").one()
    inst = db.session.query(Instance).filter_by(slug="test").one()
    db.session.add(OidcIdentity(user_id=user.id, issuer=ISSUER, sub="sub-9"))
    db.session.add(ProvisioningAccount(instance_id=inst.id, farm_id=FARM, idempotency_key="k-2",
                                       holder_issuer=ISSUER, holder_sub="sub-1"))
    db.session.commit()
    assert client.post(URL, json=body()).status_code == 201
