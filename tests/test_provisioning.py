"""Provisioning par billing (lot L4, doc/provisioning.md) : jeton, comptes, usage, jeu d'exemple et C-13,
export et import (aller-retour), purge, connexion par le compte Ekylibre."""
import json
import shutil
import sqlite3
import time
import uuid
import zipfile
from pathlib import Path
from urllib.parse import urlparse

import pytest
from joserfc import jwt
from joserfc.jwk import KeySet, RSAKey

from app.extensions import db
from app.models import Instance, InstanceMembership, User
from app.models.provisioning import OidcIdentity, ProvisioningAccount

ISSUER = "https://id.ekylibre.farm/realms/ekylibre-dev"
PROD_ISSUER = "https://id.ekylibre.farm/realms/ekylibre-farm"
FIXTURE = Path(__file__).parent / "fixtures" / "demo-data"
KEY = RSAKey.generate_key(2048, parameters={"kid": "k1"})
OTHER_KEY = RSAKey.generate_key(2048, parameters={"kid": "k1"})


def billing_token(key=KEY, **over):
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": "lyvre", "azp": "billing-provisioning", "scope": "profile provisioning:lyvre",
              "sub": "svc-billing", "iat": now, "exp": now + 300, **over}
    return jwt.encode({"alg": "RS256", "kid": "k1"}, claims, key)


def auth(token=None):
    return {"Authorization": f"Bearer {token or billing_token()}"}


@pytest.fixture(scope="session")
def template_db(tmp_path_factory):
    """Base d'Instance neuve (plan agri), provisionnée une fois : les tests la copient (sous-processus lents)."""
    from app import create_app
    from app.services.instance_provisioning import provision_sqlite_database

    path = tmp_path_factory.mktemp("template") / "agri.db"
    app = create_app("development")
    with app.app_context():
        provision_sqlite_database(f"sqlite:///{path}", chart="agri")
    return path


@pytest.fixture()
def papp(app, tmp_path, monkeypatch, template_db):
    from app.provisioning import jobs, sample, token
    from app.services import instance_provisioning

    monkeypatch.setenv("OIDC_ISSUER", ISSUER)
    monkeypatch.setenv("EXPORT_SIGNING_KEY", "k" * 40)
    monkeypatch.delenv("PASSWORD_LOGIN", raising=False)
    monkeypatch.delenv("OIDC_CLIENT_SECRET", raising=False)
    app.instance_path = str(tmp_path)
    app.config["APP_BASE_URL"] = "http://lyvre.test"

    def fast_provision(url, chart="agri"):
        path = instance_provisioning.database_file_for_url(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(template_db, path)

    monkeypatch.setattr(instance_provisioning, "provision_sqlite_database", fast_provision)
    monkeypatch.setitem(token.deps, "keys", KeySet([KEY]))
    monkeypatch.setitem(jobs.SYNC, "enabled", True)
    monkeypatch.setitem(sample.deps, "path", str(FIXTURE))
    return app


def new_farm():
    return str(uuid.uuid4())


def create(client, farm_id=None, key=None, email="titulaire@ferme.test", sub=None, **extra):
    farm_id = farm_id or new_farm()
    body = {"idempotency_key": key or f"sub-{farm_id}", "farm_id": farm_id,
            "holder": {"issuer": ISSUER, "sub": sub or f"kc-{farm_id[:8]}", "email": email, "name": "Jeanne Titulaire"},
            "farm": {"siret": "12345678901234", "legal_name": "GAEC des Tests"}, "options": [], "quotas": {"users": 3},
            **extra}
    return farm_id, client.post("/api/v1/provisioning/accounts", json=body, headers=auth())


def instance_of(farm_id):
    return db.session.query(Instance).filter_by(slug=f"f-{farm_id[:8]}").one()


def tenant_count(inst, table):
    from app.services.instance_provisioning import database_file_for_url
    conn = sqlite3.connect(str(database_file_for_url(inst.database_url)))
    try:
        return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    finally:
        conn.close()


# --- Jeton --------------------------------------------------------------------------------------

def test_health_without_token(papp):
    res = papp.test_client().get("/api/v1/provisioning/health")
    assert res.status_code == 200 and res.get_json()["contract"] == 1 and res.get_json()["enabled"] is True


def test_closed_without_issuer(app, monkeypatch):
    monkeypatch.delenv("OIDC_ISSUER", raising=False)
    res = app.test_client().get(f"/api/v1/provisioning/accounts/{new_farm()}", headers=auth())
    assert res.status_code == 404


@pytest.mark.parametrize("headers,status", [
    ({}, 401),
    ({"Authorization": "Bearer pas-un-jwt"}, 401),
    ("bad_signature", 401),
    ("farm_realm", 401),
    ("other_audience", 401),
    ("expired", 401),
    ("no_scope", 403),
    ("other_client", 403),
    ({"Authorization": "Bearer lyv_abcdefgh_" + "s" * 43}, 401),
])
def test_tokens_refused(papp, headers, status):
    tokens = {
        "bad_signature": lambda: billing_token(OTHER_KEY),
        "farm_realm": lambda: billing_token(iss=PROD_ISSUER),
        "other_audience": lambda: billing_token(aud="fourmy"),
        "expired": lambda: billing_token(exp=int(time.time()) - 3600),
        "no_scope": lambda: billing_token(scope="profile provisioning:fourmy"),
        "other_client": lambda: billing_token(azp="lyvre"),
    }
    if isinstance(headers, str):
        headers = auth(tokens[headers]())
    res = papp.test_client().get(f"/api/v1/provisioning/accounts/{new_farm()}", headers=headers)
    assert res.status_code == status
    assert res.mimetype == "application/problem+json"


def test_user_session_refused(papp, login_as):
    client = login_as(is_admin=True)
    res = client.post("/api/v1/provisioning/accounts", json={"idempotency_key": "x", "farm_id": new_farm()})
    assert res.status_code == 401


def test_environment_issuer_must_match_realm():
    from app.environment import EnvironmentMismatch, check_issuer

    check_issuer("staging", ISSUER)
    with pytest.raises(EnvironmentMismatch):
        check_issuer("staging", PROD_ISSUER)
    with pytest.raises(EnvironmentMismatch):
        check_issuer("production", ISSUER)


# --- Comptes ------------------------------------------------------------------------------------

def test_create_is_idempotent(papp):
    client = papp.test_client()
    farm_id, res = create(client)
    assert res.status_code == 201, res.get_json()
    body = res.get_json()
    assert body["external_id"] == farm_id and body["data_mode"] == "empty" and body["slug"] == f"f-{farm_id[:8]}"
    assert body["url"] == "http://lyvre.test/"
    _, again = create(client, farm_id)
    assert again.status_code == 200 and again.get_json() == body
    inst = instance_of(farm_id)
    assert inst.chart == "agri" and inst.label == "GAEC des Tests"
    holder = db.session.query(User).filter_by(email="titulaire@ferme.test").one()
    member = db.session.query(InstanceMembership).filter_by(instance_id=inst.id, user_id=holder.id).one()
    assert member.role == "admin"
    assert db.session.query(OidcIdentity).filter_by(user_id=holder.id, issuer=ISSUER).count() == 1


def test_create_conflicts_and_validation(papp):
    client = papp.test_client()
    farm_id, _ = create(client)
    _, res = create(client, key=f"sub-{farm_id}")     # même clé, autre ferme
    assert res.status_code == 409
    bad = client.post("/api/v1/provisioning/accounts", json={"idempotency_key": "k", "farm_id": "pas-un-uuid",
                                                             "holder": {}}, headers=auth())
    assert bad.status_code == 400
    other_realm = {"idempotency_key": "k1", "farm_id": new_farm(),
                   "holder": {"issuer": PROD_ISSUER, "sub": "s", "email": "a@b.test"}}
    assert client.post("/api/v1/provisioning/accounts", json=other_realm, headers=auth()).status_code == 400


def test_existing_user_linked_by_email(papp):
    user = User(email="deja@ferme.test", full_name="Déjà là", is_admin=False)
    user.set_password("x")
    db.session.add(user)
    db.session.commit()
    _, res = create(papp.test_client(), email="deja@ferme.test")
    assert res.status_code == 201
    assert db.session.query(OidcIdentity).filter_by(user_id=user.id).count() == 1


def test_get_patch_suspend(papp):
    from app.access import role_for

    client = papp.test_client()
    farm_id, res = create(client)
    url = f"/api/v1/provisioning/accounts/{farm_id}"
    state = client.get(url, headers=auth()).get_json()
    assert state["status"] == "active" and state["data_mode"] == "empty" and state["quotas"] == {"users": 3}
    assert client.patch(url, json={}, headers=auth()).status_code == 400
    assert client.patch(url, json={"status": "paused"}, headers=auth()).status_code == 400
    res = client.patch(url, json={"status": "suspended", "options": ["paie"]}, headers=auth())
    assert res.status_code == 200 and res.get_json()["status"] == "suspended" and res.get_json()["options"] == ["paie"]
    inst = instance_of(farm_id)
    holder = db.session.query(User).filter_by(email="titulaire@ferme.test").one()
    assert role_for(holder, inst) is None        # suspendue : plus d'accès
    client.patch(url, json={"status": "active"}, headers=auth())
    db.session.refresh(inst)
    assert role_for(holder, inst) == "admin"
    assert client.get(f"/api/v1/provisioning/accounts/{new_farm()}", headers=auth()).status_code == 404


def test_usage(papp):
    client = papp.test_client()
    farm_id, _ = create(client)
    usage = client.get(f"/api/v1/provisioning/accounts/{farm_id}/usage", headers=auth()).get_json()
    assert set(usage) == {"last_login_at", "active_users_7d", "active_users_30d", "counters", "storage_bytes",
                          "last_export_at"}
    assert usage["counters"]["entries"] == 0 and usage["storage_bytes"] > 0 and usage["last_login_at"] is None


def test_members_for_the_billing_reconciliation(papp):
    """Membres de l'Instance (C-4) : e-mail, rôle, identités Ekylibre ; jeton exigé."""
    from app.models import InstanceMembership

    client = papp.test_client()
    farm_id, _ = create(client)
    url = f"/api/v1/provisioning/accounts/{farm_id}/members"
    assert client.get(url).status_code == 401
    inst = instance_of(farm_id)
    paul = User(email="Paul@Asso.fr", is_active=True)
    paul.set_password("x" * 12)
    db.session.add(paul)
    db.session.flush()
    db.session.add(InstanceMembership(user_id=paul.id, instance_id=inst.id, role="accountant"))
    db.session.commit()
    items = client.get(url, headers=auth()).get_json()["items"]
    assert items == [
        {"email": "paul@asso.fr", "role": "accountant", "is_active": True, "identities": []},
        {"email": "titulaire@ferme.test", "role": "admin", "is_active": True,
         "identities": [{"issuer": ISSUER, "sub": f"kc-{farm_id[:8]}"}]},
    ]
    assert client.get(f"/api/v1/provisioning/accounts/{new_farm()}/members", headers=auth()).status_code == 404


# --- Données : empty → real, jeu d'exemple, C-13 -----------------------------------------------

def _member_client(papp, farm_id):
    inst = instance_of(farm_id)
    holder = db.session.query(User).filter_by(email="titulaire@ferme.test").one()
    client = papp.test_client()
    with client.session_transaction() as sess:
        sess["_user_id"], sess["_fresh"], sess["instance_id"] = str(holder.id), True, inst.id
    return client, inst


def test_first_write_makes_instance_real(papp):
    client = papp.test_client()
    farm_id, _ = create(client)
    member, inst = _member_client(papp, farm_id)
    assert member.get("/api/v1/session").get_json()["instance"]["data_mode"] == "empty"
    member.post("/api/v1/session/instance", json={"instance_id": inst.id})     # choix d'instance : pas une donnée
    db.session.refresh(inst)
    assert inst.data_mode == "empty"
    res = member.post("/api/v1/projects", json={"name": "Projet test"})
    assert res.status_code < 300, res.get_json()
    db.session.refresh(inst)
    assert inst.data_mode == "real"
    res = client.post(f"/api/v1/provisioning/accounts/{farm_id}/sample", json={"action": "load"}, headers=auth())
    assert res.status_code == 409


def test_sample_load_clear_and_c13(papp, instance):
    client = papp.test_client()
    other_entries = tenant_count(instance, "journal_entries")
    farm_id, _ = create(client)
    res = client.post(f"/api/v1/provisioning/accounts/{farm_id}/sample", json={"action": "load"}, headers=auth())
    assert res.status_code == 202 and res.headers["Location"].endswith(res.get_json()["job_id"])
    job = client.get(res.headers["Location"], headers=auth()).get_json()
    assert job["state"] == "done", job["error"]
    inst = instance_of(farm_id)
    db.session.refresh(inst)
    assert inst.data_mode == "sample" and tenant_count(inst, "journal_entries") > 0
    assert tenant_count(instance, "journal_entries") == other_entries          # autre Instance intacte
    assert db.session.query(Instance).filter(Instance.slug.like("%chargement%")).count() == 0
    holder = db.session.query(User).filter_by(email="titulaire@ferme.test").one()
    assert db.session.query(InstanceMembership).filter_by(instance_id=inst.id).one().user_id == holder.id

    member, _ = _member_client(papp, farm_id)
    refused = member.post("/api/v1/imports/fec", data={})
    assert refused.status_code == 409 and refused.get_json()["error"]["code"] == "sample_mode"

    res = client.post(f"/api/v1/provisioning/accounts/{farm_id}/sample", json={"action": "clear"}, headers=auth())
    assert client.get(res.headers["Location"], headers=auth()).get_json()["state"] == "done"
    db.session.refresh(inst)
    assert inst.data_mode == "empty" and tenant_count(inst, "journal_entries") == 0

    client.post(f"/api/v1/provisioning/accounts/{farm_id}/sample", json={"action": "load"}, headers=auth())
    fresh = member.post("/api/v1/instance/start-fresh")
    assert fresh.status_code == 200, fresh.get_json()
    db.session.refresh(inst)
    assert inst.data_mode == "real" and tenant_count(inst, "journal_entries") == 0
    res = client.post(f"/api/v1/provisioning/accounts/{farm_id}/sample", json={"action": "load"}, headers=auth())
    assert res.status_code == 409


# --- Export, import, purge ----------------------------------------------------------------------

def _download(papp, url):
    parsed = urlparse(url)
    return papp.test_client().get(f"{parsed.path}?{parsed.query}")


def _fetch_via_client(papp):
    def fetch(url, dest):
        from app.provisioning.archive import ArchiveError
        res = _download(papp, url)
        if res.status_code != 200:
            raise ArchiveError(f"Téléchargement de l'export refusé ({res.status_code}).")
        dest.write_bytes(res.get_data())
    return fetch


def test_export_import_round_trip_and_purge(papp, monkeypatch):
    from app.provisioning import archive

    client = papp.test_client()
    farm_id, _ = create(client)
    client.post(f"/api/v1/provisioning/accounts/{farm_id}/sample", json={"action": "load"}, headers=auth())
    src_slug = instance_of(farm_id).slug
    upload_dir = Path(papp.instance_path) / "uploads" / src_slug
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / "piece.pdf").write_bytes(b"%PDF-1.4 test")

    res = client.post(f"/api/v1/provisioning/accounts/{farm_id}/exports", headers=auth())
    assert res.status_code == 202
    export = client.get(res.headers["Location"], headers=auth()).get_json()
    assert export["state"] == "done", export["error"]
    assert export["manifest"]["format"] == "lyvre-instance/1" and export["manifest"]["counts"]["journal_entries"] > 0
    assert export["download_url"].startswith("http://lyvre.test/api/v1/provisioning/exports/")
    first = _download(papp, export["download_url"])
    assert first.status_code == 200 and first.headers["x-content-sha256"] == export["sha256"]
    assert _download(papp, export["download_url"]).status_code == 410            # usage unique
    usage = client.get(f"/api/v1/provisioning/accounts/{farm_id}/usage", headers=auth()).get_json()
    assert usage["last_export_at"] is not None

    # Import dans une autre ferme (transfert) : mêmes comptages, pièces jointes reprises.
    monkeypatch.setitem(archive.deps, "fetch", _fetch_via_client(papp))
    link = client.get(f"/api/v1/provisioning/exports/{export['export_id']}", headers=auth()).get_json()
    target, res = create(client, email="autre@ferme.test", sub="kc-other",
                         **{"import": {"url": link["download_url"], "sha256": link["sha256"]}})
    assert res.status_code == 202, res.get_json()
    imported = client.get(res.headers["Location"], headers=auth()).get_json()
    assert imported["state"] == "done", imported["error"]
    assert imported["counts"] == export["manifest"]["counts"]
    dst = instance_of(target)
    assert dst.data_mode == "sample"
    assert (Path(papp.instance_path) / "uploads" / dst.slug / "piece.pdf").read_bytes() == b"%PDF-1.4 test"
    _, replay = create(client, target, email="autre@ferme.test", sub="kc-other",
                       **{"import": {"url": link["download_url"], "sha256": link["sha256"]}})
    assert replay.status_code == 202 and replay.get_json()["import_id"] == imported["import_id"]

    # Lien étranger : refusé.
    _, bad = create(client, email="x@ferme.test", sub="kc-x",
                    **{"import": {"url": "https://ailleurs.test/fichier.zip", "sha256": "0" * 64}})
    assert bad.status_code == 400

    # Purge : refusée tant que l'Instance est active, puis 202, puis 410.
    url = f"/api/v1/provisioning/accounts/{farm_id}"
    assert client.delete(url, headers=auth()).status_code == 409
    client.patch(url, json={"status": "suspended"}, headers=auth())
    res = client.delete(url, headers=auth())
    assert res.status_code == 202
    assert client.get(res.headers["Location"], headers=auth()).get_json()["state"] == "done"
    assert client.get(url, headers=auth()).status_code == 410
    assert client.delete(url, headers=auth()).status_code == 410
    assert db.session.query(Instance).filter_by(slug=src_slug).count() == 0
    assert not upload_dir.exists() and not (Path(papp.instance_path) / "exports" / farm_id).exists()
    assert db.session.query(User).filter_by(email="titulaire@ferme.test").count() == 0
    assert db.session.query(ProvisioningAccount).filter_by(farm_id=target).count() == 1      # l'autre reste


def test_import_checks(papp, tmp_path):
    from app.provisioning import archive

    client = papp.test_client()
    farm_id, _ = create(client)
    built = archive.build_export(instance_of(farm_id), farm_id)
    path = Path(built["path"])
    (tmp_path / "a").mkdir()
    with pytest.raises(archive.ArchiveError, match="SHA-256"):
        archive.unpack(path, tmp_path / "a", "0" * 64)

    def rewrite(change, name):
        out = tmp_path / name
        with zipfile.ZipFile(path) as src, zipfile.ZipFile(out, "w") as dst:
            for item in src.infolist():
                data = src.read(item.filename)
                if item.filename == "manifest.json":
                    manifest = json.loads(data)
                    change(manifest)
                    data = json.dumps(manifest).encode()
                dst.writestr(item, data)
        return out

    def newer(manifest):
        manifest["schema"] = "ffffffffffff"
    for name, change, message in (
        ("newer.zip", newer, "schéma"),
        ("counts.zip", lambda m: m["counts"].update(accounts=m["counts"]["accounts"] + 1), "Nombre de lignes"),
        ("format.zip", lambda m: m.update(format="fourmy-farm/1"), "Format"),
    ):
        workdir = tmp_path / name.replace(".zip", "")
        workdir.mkdir()
        with pytest.raises(archive.ArchiveError, match=message):
            archive.unpack(rewrite(change, name), workdir, None)
    (tmp_path / "ok").mkdir()
    manifest = archive.unpack(path, tmp_path / "ok", built["sha256"])
    assert manifest["schema"] == archive.schema_head()


def test_nightly_export_only_real(papp):
    from app.provisioning import archive

    client = papp.test_client()
    empty_farm, _ = create(client)
    real_farm, _ = create(client, email="reel@ferme.test", sub="kc-real")
    inst = instance_of(real_farm)
    inst.data_mode = "real"
    db.session.commit()
    done = archive.export_all(papp)
    assert [d["farm_id"] for d in done] == [real_farm]
    assert list((Path(papp.instance_path) / "exports" / real_farm).glob("*.zip"))
    assert not list((Path(papp.instance_path) / "exports").glob(f"{empty_farm}/*.zip"))


def test_interrupted_job_reads_failed(papp):
    from app.models.provisioning import ProvisioningJob
    from app.provisioning import jobs

    job = ProvisioningJob(farm_id=new_farm(), kind="export", state="running")
    db.session.add(job)
    db.session.commit()
    assert jobs.get(job.id).state == "failed"


# --- Connexion par le compte Ekylibre ----------------------------------------------------------

def claims(**over):
    return {"sub": "kc-1", "email": "Jeanne@Ferme.test", "email_verified": True, "name": "Jeanne",
            "groups": ["app:lyvre", "app:fourmy"], **over}


def test_oidc_user_rules(papp):
    from app import oidc

    with pytest.raises(oidc.LoginRefused):
        oidc.user_for(claims(groups=["app:fourmy"]), ISSUER)
    with pytest.raises(oidc.LoginRefused):
        oidc.user_for(claims(email_verified=False), ISSUER)
    user = oidc.user_for(claims(), ISSUER)
    assert user.email == "jeanne@ferme.test" and user.last_login_at is not None
    again = oidc.user_for(claims(email="nouvelle@ferme.test"), ISSUER)      # par (issuer, sub), pas l'e-mail
    assert again.id == user.id
    admin = User(email="admin@ferme.test", is_admin=True)
    admin.set_password("x")
    db.session.add(admin)
    db.session.commit()
    with pytest.raises(oidc.LoginRefused):
        oidc.user_for(claims(sub="kc-2", email="admin@ferme.test"), ISSUER)


def test_oidc_callback_logs_in(papp, monkeypatch):
    from app import oidc

    monkeypatch.setenv("OIDC_CLIENT_SECRET", "s" * 32)
    client = papp.test_client()
    create(client, email="jeanne@ferme.test", sub="kc-1")
    monkeypatch.setitem(oidc.deps, "exchange", lambda: claims())
    res = client.get("/auth/oidc/callback")
    assert res.status_code == 302 and res.headers["Location"] == "/"
    session = client.get("/api/v1/session").get_json()
    assert session["user"]["email"] == "jeanne@ferme.test" and session["instance"]["data_mode"] == "empty"
    monkeypatch.setitem(oidc.deps, "exchange", lambda: claims(sub="kc-9", email="x@y.test", groups=[]))
    refused = papp.test_client().get("/auth/oidc/callback")
    assert "sso_error=" in refused.headers["Location"]


def test_password_login_reserved_to_admins(papp, monkeypatch):
    monkeypatch.setenv("PASSWORD_LOGIN", "admin")
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "s" * 32)
    for email, admin in (("client@ferme.test", False), ("root@ferme.test", True)):
        user = User(email=email, is_admin=admin)
        user.set_password("motdepasse")
        db.session.add(user)
    db.session.commit()
    client = papp.test_client()
    refused = client.post("/api/v1/session/login", json={"email": "client@ferme.test", "password": "motdepasse"})
    assert refused.status_code == 403 and refused.get_json()["error"]["code"] == "sso_required"
    page = client.get("/login").get_data(as_text=True)
    assert 'name="lyvre-sso"' in page and 'data-password-admin-only="1"' in page
    ok = papp.test_client().post("/api/v1/session/login", json={"email": "root@ferme.test", "password": "motdepasse"})
    assert ok.status_code == 200
