"""Configuration › Structure, en libre-service pour l'administrateur de la structure : passage en
partie double (plans asso et agri) et sauvegarde .zip de SA structure (jamais d'une autre)."""
import io
import sqlite3
import zipfile

import pytest

from app.extensions import db
from app.models import Instance

URL_DOUBLE = "/api/v1/organization/double-entry"
URL_BACKUP = "/api/v1/organization/backup"


def _simple(chart="asso"):
    inst = Instance.query.filter_by(slug="test").one()
    inst.chart, inst.bookkeeping = chart, "simple"
    db.session.commit()
    return inst


# ------------------------------------------------------------------ partie double

@pytest.mark.parametrize("role", ["treasurer", "accountant"])
def test_double_entry_refused_below_instance_admin(login_as, role):
    client = login_as(role=role)
    inst = _simple()
    assert client.post(URL_DOUBLE).status_code == 403
    db.session.refresh(inst)
    assert inst.bookkeeping == "simple"


@pytest.mark.parametrize("chart", ["asso", "agri"])
def test_instance_admin_switches_to_double(login_as, chart):
    client = login_as(role="admin")
    inst = _simple(chart)
    resp = client.post(URL_DOUBLE)
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["bookkeeping"] == "double"
    db.session.refresh(inst)
    assert inst.bookkeeping == "double"
    assert client.get("/api/v1/session").get_json()["instance"]["bookkeeping"] == "double"
    # Déjà en partie double : rien à faire (le retour au simple n'est pas offert ici).
    assert client.post(URL_DOUBLE).status_code == 409


def test_global_admin_switches_agri_from_instance_page(login_as):
    client = login_as(is_admin=True)
    inst = _simple("agri")
    resp = client.patch(f"/api/v1/instances/{inst.id}", json={"label": inst.label, "bookkeeping": "double"})
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["item"]["bookkeeping"] == "double"


def test_double_entry_blocked_in_demo():
    from app import demo
    assert demo.blocked("POST", URL_DOUBLE)
    assert not demo.blocked("GET", URL_BACKUP)


# ------------------------------------------------------------------ sauvegarde

@pytest.fixture()
def tenants(app, tmp_path, monkeypatch):
    """Instance de test sur sa base, pièces jointes de « test » et d'une autre instance « voisine »."""
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    (tmp_path / "uploads" / "test" / "achats").mkdir(parents=True)
    (tmp_path / "uploads" / "test" / "achats" / "1-facture.pdf").write_bytes(b"%PDF test")
    (tmp_path / "uploads" / "test" / "tmp").mkdir()
    (tmp_path / "uploads" / "test" / "tmp" / "attente").write_bytes(b"en attente")
    other_db = tmp_path / "voisine.db"
    conn = sqlite3.connect(other_db)
    conn.execute("CREATE TABLE secret (v TEXT)")
    conn.commit()
    conn.close()
    (tmp_path / "uploads" / "voisine").mkdir(parents=True)
    (tmp_path / "uploads" / "voisine" / "confidentiel.pdf").write_bytes(b"%PDF voisine")
    other = Instance(slug="voisine", label="Voisine", database_url=f"sqlite:///{other_db}")
    db.session.add(other)
    db.session.commit()
    return tmp_path, other


@pytest.mark.parametrize("role", ["treasurer", "accountant"])
def test_backup_refused_below_instance_admin(login_as, tenants, role):
    assert login_as(role=role).get(URL_BACKUP).status_code == 403


def test_backup_contains_only_current_instance(login_as, tenants):
    tmp_path, other = tenants
    client = login_as(role="admin")
    resp = client.get(URL_BACKUP)
    assert resp.status_code == 200
    assert resp.mimetype == "application/zip"
    disposition = resp.headers["Content-Disposition"]
    assert "attachment" in disposition and "test-" in disposition and "voisine" not in disposition
    with zipfile.ZipFile(io.BytesIO(resp.data)) as archive:
        assert sorted(archive.namelist()) == ["database.db", "uploads/achats/1-facture.pdf"]
        data = archive.read("database.db")
    resp.close()
    copy = tmp_path / "copie.db"
    copy.write_bytes(data)
    conn = sqlite3.connect(copy)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    conn.close()
    assert "accounts" in tables and "secret" not in tables
    # Rien n'est conservé ni listé parmi les sauvegardes de l'administrateur global.
    backups = tmp_path / "backups"
    assert not backups.exists() or not list(backups.iterdir())


def test_backup_ignores_any_instance_parameter(login_as, tenants):
    _, other = tenants
    client = login_as(role="admin")
    resp = client.get(f"{URL_BACKUP}?instance_id={other.id}&slug=voisine")
    with zipfile.ZipFile(io.BytesIO(resp.data)) as archive:
        assert "uploads/confidentiel.pdf" not in archive.namelist()
    resp.close()
    assert client.get(f"{URL_BACKUP}/../../instances/{other.id}").status_code in (403, 404)


def test_backup_refused_for_non_sqlite_instance(login_as, tenants, monkeypatch):
    from app.services import instance_backup
    client = login_as(role="admin")
    monkeypatch.setattr(instance_backup, "is_sqlite_instance", lambda inst: False)  # Postgres : pg_dump
    assert client.get(URL_BACKUP).status_code == 409
