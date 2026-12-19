"""Démo unifiée GAEC JOULIN (lot W4, app/services/demo_load.py) : décalage des dates, chargement complet depuis une
copie du jeu (tests/fixtures/demo-data), remplacement tout-ou-rien, clé de Duke sur le MCP, routes de rechargement."""
import json
import os
import smtplib
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pytest
import requests

from app import demo
from app.extensions import db
from app.models import Instance, InstanceMembership, User
from app.services import demo_load

# Envoi HTTP d'origine, pris avant que la garde de la démonstration ne coupe les services externes.
REAL_SEND = requests.Session.send
FIXTURE = Path(__file__).parent / "fixtures" / "demo-data"          # format lyvre-demo/2 (demo-data 2026.12.3)
FIXTURE_V1 = Path(__file__).parent / "fixtures" / "demo-data-v1"    # format lyvre-demo/1 (jusqu'à 2026.12.2)
SERVICE_KEY = "lyv_dukedemo01_" + "s" * 43
ADMIN_TOKEN = "t" * 40


def _set_env(monkeypatch):
    monkeypatch.setenv("LYVRE_DEMO", "1")
    monkeypatch.setenv("LYVRE_DEMO_SERVICE_KEY", SERVICE_KEY)
    monkeypatch.setenv("LYVRE_DEMO_ADMIN_TOKEN", ADMIN_TOKEN)
    # Comme sur demo.lyvre.org : connexion avec preuve ALTCHA ; le chargement se connecte sans (client interne).
    monkeypatch.setenv("LYVRE_DEMO_ALTCHA_SECRET", "a" * 32)
    monkeypatch.delenv("DEMO_ALLOWED_HOSTS", raising=False)
    monkeypatch.setattr(requests.Session, "send", requests.Session.send)
    monkeypatch.setattr(smtplib.SMTP, "connect", smtplib.SMTP.connect)


@pytest.fixture(autouse=True)
def app_env(monkeypatch):
    """Avant l'application (tests/conftest.py)."""
    _set_env(monkeypatch)


@pytest.fixture()
def demo_app(app, tmp_path):
    app.instance_path = str(tmp_path)
    visitor = User(email=demo.credentials()["email"], full_name="Visiteur", is_admin=False, is_active=True)
    visitor.set_password(demo.credentials()["password"])
    db.session.add(visitor)
    db.session.commit()
    return app


@pytest.mark.parametrize("case", json.loads((FIXTURE / "ref" / "date-shift-cases.json").read_text("utf-8")),
                         ids=lambda c: c["name"])
def test_date_shift_cases(case):
    """Mêmes cas que Fourmy et Aiffel (ref/date-shift-cases.json de demo-data)."""
    today = date.fromisoformat(case["today"])
    delta = demo_load.delta_for(today, 2026)
    assert delta == case["delta"]
    clock = demo_load.Clock(today=today, delta=delta)
    assert clock.iso(case["source"]) == case["expected"]
    assert (not clock.past(case["source"])) is case["future"]


def test_fec_dates_are_shifted():
    line = "AN\tÀ-nouveaux\tAN000001\t20240229\t512\tBanque\t\t\tBO\t20240229\tx\t1,00\t0,00\t\t\t20240229\t\tEUR"
    out = demo_load.shift_fec("header\n" + line, -1).splitlines()[1].split("\t")
    assert (out[3], out[9], out[15]) == ("20230228", "20230228", "20230228")


def test_bundle_is_checked_against_its_manifest(tmp_path):
    copy = tmp_path / "demo-data"
    import shutil
    shutil.copytree(FIXTURE, copy)
    assert demo_load.read_bundle(copy).version
    (copy / "lyvre" / "n" / "sales.json").write_text("[]", encoding="utf-8")
    with pytest.raises(demo_load.DemoLoadError, match="empreinte"):
        demo_load.read_bundle(copy)


def _result(db_path: Path, start: str) -> int:
    with sqlite3.connect(db_path) as conn:
        return conn.execute(
            "SELECT SUM(l.credit_cents - l.debit_cents) FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id "
            "JOIN accounts a ON a.id = l.account_id JOIN fiscal_years f ON f.id = e.fiscal_year_id "
            "WHERE f.start_date = ? AND (a.code LIKE '6%' OR a.code LIKE '7%')", (start,)).fetchone()[0]


def _sum(db_path: Path, start: str, prefix: str) -> int:
    with sqlite3.connect(db_path) as conn:
        return conn.execute(
            "SELECT COALESCE(SUM(l.credit_cents - l.debit_cents), 0) FROM journal_lines l "
            "JOIN journal_entries e ON e.id = l.entry_id JOIN accounts a ON a.id = l.account_id "
            "JOIN fiscal_years f ON f.id = e.fiscal_year_id WHERE f.start_date = ? AND a.code LIKE ? "
            "AND e.source IS NOT 'opening'", (start, f"{prefix}%")).fetchone()[0]


def _years(db_path: Path) -> dict[str, str]:
    with sqlite3.connect(db_path) as conn:
        return dict(conn.execute("SELECT label, status FROM fiscal_years ORDER BY start_date").fetchall())


def test_full_load_then_failed_reload_keeps_the_base(demo_app, monkeypatch):
    summary = demo_load.load(path=str(FIXTURE), today=date(2026, 3, 15), app=demo_app)
    expected = json.loads((FIXTURE / "lyvre" / "expected.json").read_text("utf-8"))
    final = Path(demo_app.instance_path) / "tenants" / "gaec-joulin.db"
    assert final.exists() and not final.with_suffix(".db.part").exists()
    assert summary["delta"] == 0 and summary["service_key"] is True
    # Au 15 mars : N-1 saisi en entier (ventes, bons de l'été), N : deux factures de lait, aucune récolte (bons et
    # ventes de l'été écartés), tout le reste à venir.
    assert summary["counts"]["sales"] == expected["n1"]["sales"] + 2
    assert summary["counts"]["deliveries"] == expected["n1"]["deliveries"]
    assert summary["skipped"]["deliveries"] == expected["n"]["deliveries"]
    assert summary["counts"]["fec_entries"] == expected["fec/FEC20241231.txt"]["entries"]
    assert _result(final, "2024-01-01") == expected["fec/FEC20241231.txt"]["result_cents"]

    instance = db.session.query(Instance).filter_by(slug="gaec-joulin").one()
    assert db.session.query(Instance).filter_by(slug=demo_load.STAGING_SLUG).first() is None
    roles = {m.user.email: m.role for m in db.session.query(InstanceMembership).filter_by(instance_id=instance.id)}
    assert roles == {demo.credentials()["email"]: "admin", demo_load.SERVICE_EMAIL: "accountant"}
    assert json.loads((Path(demo_app.instance_path) / "demo-version.json").read_text())["version"] == summary["version"]

    # Duke lit par le MCP avec sa clé, malgré la garde de la démonstration ; sans clé, refus.
    client = demo_app.test_client()
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_context", "arguments": {}}}
    resp = client.post("/mcp", json=call, headers={"Authorization": f"Bearer {SERVICE_KEY}"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert "GAEC JOULIN" in json.dumps(resp.get_json(), ensure_ascii=False)
    assert client.post("/mcp", json=call).status_code == 403
    # Outils d'agent par REST, comme les appelle Aiffel (aiffel.connectors.lyvre.client) ; écriture refusée.
    key = {"Authorization": f"Bearer {SERVICE_KEY}"}
    tools = client.get("/api/v1/agent/tools", headers=key).get_json()
    names = {t["name"] for t in tools["items"]}
    assert {"get_context", "get_balances", "search_entries"} <= names
    resp = client.post("/api/v1/agent/tools/get_context", json={}, headers=key)
    assert resp.status_code == 200, resp.get_data(as_text=True)

    # Rechargement en échec : l'ancienne base reste, rien de l'instance de chargement.
    before = final.stat().st_mtime_ns

    def boom(self):
        raise demo_load.DemoLoadError("échec simulé")

    monkeypatch.setattr(demo_load.Pieces, "entries", boom)
    with pytest.raises(demo_load.DemoLoadError, match="échec simulé"):
        demo_load.load(path=str(FIXTURE), today=date(2026, 3, 15), app=demo_app)
    assert final.stat().st_mtime_ns == before and not final.with_suffix(".db.part").exists()
    assert db.session.query(Instance).filter_by(slug=demo_load.STAGING_SLUG).first() is None

    # Rechargement réussi ensuite : la base est remplacée. Régression (recette W6) : au troisième chargement,
    # une adhésion orpheline de l'instance de chargement reprenait l'identifiant libéré (UNIQUE refusé).
    monkeypatch.undo()
    _set_env(monkeypatch)
    again = demo_load.load(path=str(FIXTURE), today=date(2026, 3, 15), app=demo_app)
    assert again["counts"] == summary["counts"] and final.stat().st_mtime_ns != before
    staging_ids = {i for (i,) in db.session.query(Instance.id)}
    assert all(m.instance_id in staging_ids for m in db.session.query(InstanceMembership))


# Dates de M-8 (5 janvier, 15 mars, 1er juillet, 18 décembre), horloge réelle figée à ce jour-là : Lyvre refuse
# un encaissement daté après le jour réel. 2027 décale tout d'un an.
M8_DATES = ["01-05", "03-15", "07-01", "12-18"]


def _check_loaded(final: Path, summary: dict, expected: dict, today: date) -> None:
    n = today.year
    years = _years(final)
    assert list(years) == [str(n - 2), str(n - 1), str(n)]
    assert years[str(n - 1)] == "provisional" and years[str(n)] == "open"
    # Chiffre d'affaires de N-1 = factures de n1/ (au prix de chaque facture, TVA du jeu).
    assert _sum(final, f"{n - 1}-01-01", "70") == round(float(expected["n1_totals"]["sales_untaxed"]) * 100)
    # N a déjà des pièces le 5 janvier (achats de début d'année).
    assert summary["counts"]["purchases"] > expected["n1"]["purchases"]


@pytest.mark.parametrize("today", [date(2026, *map(int, d.split("-"))) for d in M8_DATES] + [date(2027, 1, 5)],
                         ids=lambda d: d.isoformat())
def test_load_at_any_date_shows_a_closed_entered_year(demo_app, today):
    """Lot D2 (M-6) : à toute date, N-2 repris du FEC, N-1 saisi puis clos (ventes du jeu, inventaire), N ouvert ;
    dès le 5 janvier, N a des pièces."""
    time_machine = pytest.importorskip("time_machine")
    with time_machine.travel(datetime(today.year, today.month, today.day, 10, tzinfo=demo_load.PARIS), tick=False):
        summary = demo_load.load(path=str(FIXTURE), today=today, app=demo_app)
    expected = json.loads((FIXTURE / "lyvre" / "expected.json").read_text("utf-8"))
    _check_loaded(Path(demo_app.instance_path) / "tenants" / "gaec-joulin.db", summary, expected, today)
    # Registre des immobilisations repris en N-1 (entièrement amorti dans le jeu : pas de dotation en N-1).
    assert summary["counts"]["assets"] >= len(json.loads((FIXTURE / "lyvre" / "n1" / "assets.json").read_text("utf-8")))


@pytest.mark.skipif(os.environ.get("LYVRE_DEMO_DATA_LATEST") != "1",
                    reason="CI « demo-data » seulement : télécharge la dernière version publiée de ekylibre/demo-data")
@pytest.mark.parametrize("day", M8_DATES)
def test_latest_demo_data_release_loads(demo_app, day, tmp_path):
    """M-2 : la dernière version publiée de demo-data se charge aux quatre dates de l'année courante."""
    import time_machine

    session = requests.Session()
    session.send = REAL_SEND.__get__(session)

    today = date(date.today().year, *map(int, day.split("-")))
    bundle = demo_load.fetch_bundle("latest", cache=tmp_path / "cache", http=session)
    with time_machine.travel(datetime(today.year, today.month, today.day, 10, tzinfo=demo_load.PARIS), tick=False):
        summary = demo_load.load(path=str(bundle.root), today=today, app=demo_app)
    expected = json.loads((bundle.lyvre / "expected.json").read_text("utf-8"))
    if expected.get("format") == "lyvre-demo/2" or "n1" in expected:
        _check_loaded(Path(demo_app.instance_path) / "tenants" / "gaec-joulin.db", summary, expected, today)


def test_format_1_still_loads(demo_app):
    """Tant que la dernière version publiée de demo-data est au format 1 : N-2 et N-1 repris du FEC."""
    summary = demo_load.load(path=str(FIXTURE_V1), today=date(2026, 3, 15), app=demo_app)
    expected = json.loads((FIXTURE_V1 / "lyvre" / "expected.json").read_text("utf-8"))
    final = Path(demo_app.instance_path) / "tenants" / "gaec-joulin.db"
    assert summary["counts"]["sales"] == 2 and summary["skipped"]["deliveries"] == 5
    assert summary["counts"]["fec_entries"] == expected["fec/FEC20241231.txt"]["entries"] + \
        expected["fec/FEC20251231.txt"]["entries"]
    assert _result(final, "2025-01-01") == expected["fec/FEC20251231.txt"]["result_cents"]
    assert _years(final)["2025"] == "provisional"


def test_reload_routes(demo_app, monkeypatch):
    started = []
    monkeypatch.setattr("subprocess.Popen", lambda args, **kw: started.append(args))
    client = demo_app.test_client()
    auth = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
    assert client.get("/api/v1/demo/status").status_code == 401
    assert client.post("/api/v1/demo/reload", headers={"Authorization": "Bearer faux"}).status_code == 401
    resp = client.post("/api/v1/demo/reload", json={"ref": "2026.12.0"}, headers=auth)
    assert resp.status_code == 202 and started[0][-2:] == ["--ref", "2026.12.0"]
    assert client.post("/api/v1/demo/reload", headers=auth).status_code == 409        # déjà en cours
    assert client.get("/api/v1/demo/status", headers=auth).get_json()["state"] == "running"
    assert client.post("/api/v1/demo/reload", json={"ref": "../x"}, headers=auth).status_code in (409, 422)


def test_reload_routes_hidden_without_token(demo_app, monkeypatch):
    monkeypatch.setenv("LYVRE_DEMO_ADMIN_TOKEN", "court")
    assert demo_app.test_client().get("/api/v1/demo/status", headers={"Authorization": "Bearer court"}).status_code == 404


def test_mcp_key_requests_pass_the_demo_guard():
    assert demo.blocked("POST", "/mcp", "Bearer lyv_abc_def") is False
    assert demo.blocked("POST", "/mcp", "") is True
    assert demo.blocked("POST", "/api/v1/agent/tools/get_balances", "Bearer lyv_abc_def") is False
    assert demo.blocked("POST", "/api/v1/agent/tools/get_balances", "") is True


def test_cli_run_as_root_takes_the_instance_owner(demo_app, monkeypatch):
    """`docker exec … flask demo load` tourne en root : les fichiers doivent rester au propriétaire de l'instance."""
    import os
    from types import SimpleNamespace

    from app import commands

    calls = []
    monkeypatch.setattr(os, "geteuid", lambda: 0)
    monkeypatch.setattr(os, "stat", lambda p, *a, **k: SimpleNamespace(st_uid=1000, st_gid=1000))
    monkeypatch.setattr(os, "setgroups", lambda g: calls.append(("groups", g)))
    monkeypatch.setattr(os, "setgid", lambda g: calls.append(("gid", g)))
    monkeypatch.setattr(os, "setuid", lambda u: calls.append(("uid", u)))
    with demo_app.app_context():
        commands._drop_root_privileges()
    assert calls == [("groups", []), ("gid", 1000), ("uid", 1000)]
