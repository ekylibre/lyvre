"""« Donner un accès » sur la plateforme Ekylibre : billing d'abord, membre local ensuite (F5, C-3, C-4)."""
import pytest
import requests

from app.environment import EnvironmentMismatch, register
from app.extensions import db
from app.models import Instance, InstanceMembership, User
from app.models.provisioning import OidcIdentity, ProvisioningAccount
from app.services import billing_access

ISSUER = "https://id.ekylibre.farm/realms/ekylibre-dev"
FARM = "0b5e1c9a-7f3d-4c2e-9a11-2f6d8e4b7c10"
URL = "/api/v1/access/members"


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
    delete_reply: object = None


@pytest.fixture()
def calls(monkeypatch):
    record = Calls()
    record.reply = FakeResponse(201, {"grant_id": "g", "identity": "created", "invitation_sent": True})
    record.delete_reply = FakeResponse(204)

    def answer(reply):
        if isinstance(reply, Exception):
            raise reply
        return reply

    def fake_post(url, key, payload):
        record.append(("POST", url, key, payload))
        return answer(record.reply)

    def fake_delete(url, key, params):
        record.append(("DELETE", url, key, params))
        return answer(record.delete_reply)

    monkeypatch.setitem(billing_access.deps, "post", fake_post)
    monkeypatch.setitem(billing_access.deps, "delete", fake_delete)
    return record


@pytest.fixture()
def platform(app, monkeypatch):
    monkeypatch.setenv("PASSWORD_LOGIN", "admin")
    monkeypatch.setenv("OIDC_ISSUER", ISSUER)
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "s" * 32)
    app.config.update(APP_ENVIRONMENT="staging", BILLING_SUPPORT_URL="https://billing.test",
                      BILLING_ACCESS_API_KEY="ak_test_cle")
    return app


@pytest.fixture()
def admin(platform, login_as):
    """Administrateur de l'instance connecté par son compte Ekylibre, instance créée par billing."""
    client = login_as(role="admin")
    user = db.session.query(User).filter_by(email="user@example.org").one()
    inst = db.session.query(Instance).filter_by(slug="test").one()
    db.session.add(OidcIdentity(user_id=user.id, issuer=ISSUER, sub="sub-admin"))
    db.session.add(ProvisioningAccount(instance_id=inst.id, farm_id=FARM, idempotency_key="k-1",
                                       holder_issuer=ISSUER, holder_sub="sub-admin"))
    db.session.commit()
    return client


def _paul():
    return db.session.query(User).filter_by(email="paul@asso.fr").first()


def test_billing_gives_access_before_the_local_member(admin, calls):
    res = admin.post(URL, json={"email": "Paul@Asso.fr", "full_name": "Paul Compta", "role": "accountant"})
    assert res.status_code == 201, res.get_json()
    [(method, url, key, payload)] = calls
    assert (method, url, key) == ("POST", f"https://billing.test/internal/access/farms/{FARM}/grants", "ak_test_cle")
    assert payload["app"] == "lyvre" and payload["email"] == "paul@asso.fr"
    assert payload["full_name"] == "Paul Compta"
    assert payload["inviter"] == {"issuer": ISSUER, "sub": "sub-admin"}
    assert len(payload["request_id"]) == 36
    assert "Invitation envoyée à paul@asso.fr" in res.get_json()["notices"][0]["message"]
    assert _paul() is not None


def test_existing_ekylibre_identity_is_told_by_billing(admin, calls):
    calls.reply = FakeResponse(200, {"grant_id": "g", "identity": "existing", "invitation_sent": False})
    res = admin.post(URL, json={"email": "paul@asso.fr", "role": "accountant"})
    assert res.status_code == 201
    assert "Ekylibre prévient la personne" in res.get_json()["notices"][0]["message"]


@pytest.mark.parametrize("reply, status, words", [
    (FakeResponse(403, {"detail": "inviter_not_member"}), 403, "pas rattaché"),
    (FakeResponse(409, {"detail": "app_not_entitled"}), 409, "Lyvre n'est pas ouvert"),
    (FakeResponse(409, {"detail": "farm_suspended"}), 409, "suspendu"),
    (FakeResponse(429, {"detail": "too_many_grants"}), 429, "Trop d'accès"),
    (FakeResponse(422, {"detail": []}), 422, "refusés par Ekylibre"),
    (FakeResponse(503, {"detail": "identity unavailable"}), 503, "réessayez"),
    (FakeResponse(401), 503, "réessayez"),
    (FakeResponse(201, {"autre": 1}), 503, "réessayez"),
    (requests.ConnectionError("x"), 503, "réessayez"),
])
def test_nothing_is_created_when_billing_refuses(admin, calls, reply, status, words):
    calls.reply = reply
    res = admin.post(URL, json={"email": "paul@asso.fr", "role": "accountant"})
    assert res.status_code == status
    assert words in res.get_json()["error"]["message"]
    assert _paul() is None


def test_an_admin_without_ekylibre_identity_cannot_invite(admin, calls):
    db.session.query(OidcIdentity).delete()
    db.session.commit()
    res = admin.post(URL, json={"email": "paul@asso.fr", "role": "accountant"})
    assert res.status_code == 403 and res.get_json()["error"]["code"] == "ekylibre_account_required"
    assert calls == [] and _paul() is None


def test_local_checks_come_before_billing(admin, calls):
    assert admin.post(URL, json={"email": "paul@asso.fr", "role": "chef"}).status_code == 422
    admin.post(URL, json={"email": "paul@asso.fr", "role": "accountant"})
    again = admin.post(URL, json={"email": "paul@asso.fr", "role": "accountant"})
    assert again.status_code == 409 or again.status_code == 422
    assert len(calls) == 1


def test_removal_is_local_first_then_billing_at_best(admin, calls):
    admin.post(URL, json={"email": "paul@asso.fr", "role": "accountant"})
    paul = _paul()
    calls.delete_reply = requests.Timeout("x")
    res = admin.delete(f"{URL}/{paul.id}")
    assert res.status_code == 200
    assert db.session.query(InstanceMembership).filter_by(user_id=paul.id).count() == 0
    method, url, _key, params = calls[-1]
    assert method == "DELETE" and params == {"app": "lyvre", "email": "paul@asso.fr"}


def test_standalone_install_does_not_call_billing(admin, calls, platform):
    platform.config.update(BILLING_ACCESS_API_KEY="")
    res = admin.post(URL, json={"email": "paul@asso.fr", "role": "accountant"})
    assert res.status_code == 201 and calls == []


def test_access_key_of_the_other_mode_stops_the_start(app, monkeypatch):
    monkeypatch.setenv("APP_ENVIRONMENT", "staging")
    monkeypatch.setenv("BILLING_ACCESS_API_KEY", "ak_live_x")
    app.config["MAIL_DEFAULT_SENDER"] = "noreply@ekylibre-dev.com"
    with pytest.raises(EnvironmentMismatch, match="BILLING_ACCESS_API_KEY"):
        register(app)
    monkeypatch.setenv("BILLING_ACCESS_API_KEY", "ak_test_x")
    register(app)
    assert app.config["BILLING_ACCESS_API_KEY"] == "ak_test_x"
