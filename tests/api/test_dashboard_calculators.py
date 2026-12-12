"""Cellule « calculette » du tableau de bord (lot TB4, claudedocs/design_tableau_de_bord_parametrable.md § 5) :
mémorisation de la dernière simulation (valeurs saisies, pas le résultat), groupes A (données de la structure),
B (échéance et ton), C (dernière simulation), calculettes distantes non recalculées."""
from datetime import date, timedelta

import pytest

from app.extensions import db
from app.models import FiscalYear, UserSettings
from app.services import user_settings
from app.services.dashboard import calculator_memory
from app.services.dashboard.cells import calculators as cell

from test_agri_fixtures import _agri_instance
from test_calculators import _no_network  # noqa: F401 — aucun appel réel à l'IGN ni au Sandre

API = "/api/v1/calculators"


@pytest.fixture()
def farm(app, login_as):
    client = login_as(role="admin")
    _agri_instance()
    fy = FiscalYear(label="2026", start_date=date(2026, 1, 1), end_date=date(2026, 12, 31), vat_liable=True)
    db.session.add(fy)
    db.session.commit()
    client.fy_id = fy.id
    return client


def _cell(client, code):
    resp = client.get(f"/api/v1/dashboard/cells/calculator?fy_id={client.fy_id}&code={code}")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _memory():
    return user_settings.read(db.session.query(UserSettings).one(), "calculator_inputs")


def test_compute_remembers_the_inputs_not_the_result(farm):
    assert farm.post(f"{API}/calc-dose-semis", json={"values": {"grains": "300", "tgw": "45", "emergence": "90",
                                                               "unknown": "x"}}).status_code == 200
    entry = _memory()["calc-dose-semis"]
    assert entry["values"] == {"grains": "300", "tgw": "45", "emergence": "90"} and "headline" not in entry
    assert entry["at"][:10] == date.today().isoformat()
    # Un calcul refusé ne remplace pas la dernière simulation.
    assert farm.post(f"{API}/calc-dose-semis", json={"values": {"grains": "x"}}).status_code == 422
    assert _memory()["calc-dose-semis"]["values"]["grains"] == "300"


def test_group_c_without_then_with_a_simulation(farm):
    empty = _cell(farm, "calc-dose-semis")
    assert (empty["status"], empty["group"], empty["link"]) == ("empty", "C", "/outils/calc-dose-semis")
    farm.post(f"{API}/calc-dose-semis", json={"values": {"grains": "300", "tgw": "45", "emergence": "90"}})
    data = _cell(farm, "calc-dose-semis")
    assert data["status"] == "ok" and data["simulated"] and data["headline"][0]["value"] == "150,0 kg/ha"
    assert data["due"] is None and data["tone"] is None


@pytest.mark.parametrize("days, tone", [(400, "lichen"), (60, "paille"), (-3, "brique")])
def test_group_b_due_date_and_tone(farm, days, tone):
    expiry = date.today() + timedelta(days=days)
    farm.post(f"{API}/certiphyto", json={"values": {"expiry": expiry.isoformat(), "category": "other"}})
    data = _cell(farm, "certiphyto")
    assert (data["group"], data["status"], data["due"], data["tone"]) == ("B", "ok", expiry.isoformat(), tone)
    assert data["headline"][0]["label"] == "Valide jusqu'au"


def test_tone_bounds():
    today = date(2026, 12, 12)
    assert cell.tone(today + timedelta(days=90), today) == "paille"
    assert cell.tone(today + timedelta(days=91), today) == "lichen"
    assert cell.tone(today, today) == "paille" and cell.tone(None, today) is None


def test_group_a_computed_on_the_structure_data(farm):
    """Acomptes de TVA : l'année vient de la structure ; sans TVA de référence, la donnée manque (CA-2) ; la dernière
    simulation complète ce que la structure ne fournit pas."""
    missing = _cell(farm, "acompte-tva")
    assert (missing["group"], missing["status"]) == ("A", "missing")
    assert missing["message"] == "Donnée manquante : TVA due l'année précédente."
    farm.post(f"{API}/acompte-tva", json={"values": {"year": "2020", "due": "8400"}})
    data = _cell(farm, "acompte-tva")
    assert data["status"] == "ok" and not data["simulated"] and data["at"] == date.today().isoformat()
    assert len(data["headline"]) == 2


def test_group_a_without_any_lease(farm):
    data = _cell(farm, "fermage")
    assert data["status"] == "missing" and "aucun bail actif" in data["message"]


def test_remote_calculator_shows_the_remembered_figures(farm, monkeypatch):
    assert _cell(farm, "zonages")["status"] == "empty"
    computed = farm.post(f"{API}/zonages", json={"values": {"point": "45.8295,-0.7870"}}).get_json()["result"]
    from app.services import agri_geo
    monkeypatch.setattr(agri_geo, "_ign", lambda *a: pytest.fail("la cellule ne doit pas interroger l'IGN"))
    data = _cell(farm, "zonages")
    assert data["status"] == "ok" and data["headline"] == computed["headline"][:2]


def test_unknown_or_foreign_code_hides_the_cell(farm):
    assert _cell(farm, "nope") is None
    assert _cell(farm, "") is None


def test_memory_is_capped_oldest_first(farm, monkeypatch):
    monkeypatch.setattr(calculator_memory, "MAX_BYTES", 150)
    farm.post(f"{API}/calc-dose-semis", json={"values": {"grains": "300", "tgw": "45", "emergence": "90"}})
    farm.post(f"{API}/certiphyto", json={"values": {"expiry": "2030-01-01", "category": "other"}})
    stored = _memory()
    assert "certiphyto" in stored and "calc-dose-semis" not in stored


def test_layout_accepts_calculator_cells_and_options_give_the_group(farm):
    board = {"version": 1, "cells": [{"id": "a", "type": "calculator", "size": "small", "settings": {"code": "certiphyto"}},
                                     {"id": "b", "type": "calculator", "size": "medium", "settings": {"code": "fermage"}}]}
    assert farm.put("/api/v1/dashboard/layout", json={"layout": board}).status_code == 200
    tools = {t["value"]: t for t in farm.get("/api/v1/dashboard/settings-options").get_json()["calculators"]}
    assert tools["fermage"]["kind"] == "A" and tools["certiphyto"]["kind"] == "B" and tools["calc-dose-semis"]["kind"] == "C"
    catalog = {c["key"]: c for c in farm.get("/api/v1/dashboard/layout").get_json()["catalog"]}
    assert catalog["calculator"]["settings_schema"]["code"]["source"] == "calculators"


def test_accountant_simulation_is_remembered(app, login_as):
    accountant = login_as(role="accountant")
    _agri_instance()
    assert accountant.post(f"{API}/certiphyto", json={"values": {"expiry": "2030-01-01", "category": "other"}}).status_code == 200
    assert "certiphyto" in _memory()
