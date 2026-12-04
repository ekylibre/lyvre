"""Annexe des comptes annuels (lot F, F6.10) : sections, pré-rédaction à la demande (API Claude simulée),
validation, réouverture, présence dans la plaquette et condition de l'archivage."""
import json
from types import SimpleNamespace

import fitz
import pytest

from app.extensions import db
from app.models import AnnexSection, AssistantConversation, AssistantMessage
from app.models.fiscal_year import FY_CLOSED
from app.services.assistant import loop, settings
from app.services.editions import annex, plaquette
from test_editions_registers import books  # noqa: F401  (fixture du lot D)

API = "/api/v1/reports/annexe"


class Block(SimpleNamespace):
    def to_dict(self):
        return dict(vars(self))


class FakeClient:
    """Rejoue une réponse imposée par l'outil `rediger_annexe` ; garde les paramètres des appels."""

    def __init__(self, texts, stop="tool_use"):
        self.texts, self.stop, self.calls = texts, stop, []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **params):
        self.calls.append(json.loads(json.dumps(params, default=str)))
        return SimpleNamespace(
            content=[Block(type="tool_use", id="tu_1", name=annex.TOOL, input=self.texts)], stop_reason=self.stop,
            model="claude-haiku-5-5", usage=SimpleNamespace(input_tokens=3000, output_tokens=900,
                                                            cache_read_input_tokens=0, cache_creation_input_tokens=0))


@pytest.fixture()
def farm(app, login_as, books, monkeypatch):  # noqa: F811
    fake = FakeClient({"faits_marquants": "<h3>Activité</h3><p>Ventes de <strong>270 €</strong>.</p><script>x()</script>",
                       "methodes": "<p>Coûts historiques.</p>", "posterieurs": "<p>[À compléter : néant ?]</p>",
                       "commentaire": "<ul><li>Bénéfice de 230 €.</li></ul>"})
    monkeypatch.setattr(settings, "client", lambda timeout=None: fake)
    client = login_as(role="admin")
    from app.models import Instance
    Instance.query.filter_by(slug="test").one().chart = "agri"      # l'assistant existe pour les exploitations
    db.session.commit()
    assert client.post("/api/v1/integrations/assistant/enabled", json={"enabled": True}).status_code == 200
    assert client.put("/api/v1/integrations/assistant", json={"values": {"api_key": "sk-ant-test"}}).status_code == 200
    return {"client": client, "fake": fake, "fy": books["fy"]}


def test_opening_never_calls_the_assistant(farm):
    item = farm["client"].get(f"{API}?fy_id={farm['fy'].id}").get_json()["item"]
    assert item["status"] == "draft" and item["assistant"] is True
    assert [s["key"] for s in item["sections"]] == list(annex.SECTIONS)
    assert all(s["body_html"] == "" and s["origin"] is None for s in item["sections"])
    assert farm["fake"].calls == [] and AnnexSection.query.count() == 0


def test_draft_all_then_edit_one(farm):
    client, fy = farm["client"], farm["fy"]
    resp = client.post(f"{API}/draft", json={"fy_id": fy.id})
    assert resp.status_code == 200, resp.get_json()
    call = farm["fake"].calls[0]
    assert call["tool_choice"] == {"type": "tool", "name": annex.TOOL}
    assert set(call["tools"][0]["input_schema"]["required"]) == set(annex.SECTIONS)
    question = call["messages"][0]["content"]
    assert "# Compte de résultat" in question and "# Immobilisations acquises sur l'exercice" in question
    sections = {s["key"]: s for s in resp.get_json()["item"]["sections"]}
    assert sections["faits_marquants"]["origin"] == "assistant"
    assert "<script>" not in sections["faits_marquants"]["body_html"]                   # HTML nettoyé
    assert "<strong>270 €</strong>" in sections["faits_marquants"]["body_html"]
    # usage compté dans le quota, conversation cachée de la liste
    conv = AssistantConversation.query.filter_by(purpose="annex").one()
    assert AssistantMessage.query.filter_by(conversation_id=conv.id, role="assistant").one().output_tokens == 900
    assert loop.month_usage() >= 3900
    assert client.get("/api/v1/assistant/conversations").get_json()["items"] == []
    assert client.get(f"/api/v1/assistant/conversations/{conv.id}").status_code == 404
    resp = client.put(f"{API}/sections/methodes", json={"fy_id": fy.id, "body_html": "<p>Coûts historiques, PCG.</p>"})
    methodes = next(s for s in resp.get_json()["item"]["sections"] if s["key"] == "methodes")
    assert methodes["origin"] == "assistant_edited" and methodes["updated_by"]


def test_draft_one_section_and_manual_text(farm):
    client, fy = farm["client"], farm["fy"]
    client.put(f"{API}/sections/posterieurs", json={"fy_id": fy.id, "body_html": "<p>Néant.</p>"})
    item = client.get(f"{API}?fy_id={fy.id}").get_json()["item"]
    assert next(s for s in item["sections"] if s["key"] == "posterieurs")["origin"] == "manual"
    resp = client.post(f"{API}/draft", json={"fy_id": fy.id, "keys": ["commentaire"]})
    assert resp.status_code == 200
    assert farm["fake"].calls[0]["tools"][0]["input_schema"]["required"] == ["commentaire"]
    sections = {s["key"]: s for s in resp.get_json()["item"]["sections"]}
    assert sections["posterieurs"]["body_html"] == "<p>Néant.</p>"                      # intacte
    assert sections["faits_marquants"]["body_html"] == ""
    assert client.post(f"{API}/draft", json={"fy_id": fy.id, "keys": ["inconnue"]}).status_code == 404


def test_validate_freezes_and_reopen(farm):
    client, fy = farm["client"], farm["fy"]
    assert client.post(f"{API}/validate", json={"fy_id": fy.id}).status_code == 422          # vide
    client.put(f"{API}/sections/methodes", json={"fy_id": fy.id, "body_html": "<p>PCG.</p>"})
    resp = client.post(f"{API}/validate", json={"fy_id": fy.id})
    assert resp.status_code == 200 and resp.get_json()["item"]["status"] == "validated"
    assert resp.get_json()["item"]["validated_by"]
    assert client.put(f"{API}/sections/methodes", json={"fy_id": fy.id, "body_html": "<p>x</p>"}).status_code == 409
    assert client.post(f"{API}/draft", json={"fy_id": fy.id}).status_code == 409
    assert farm["fake"].calls == []
    assert client.post(f"{API}/reopen", json={"fy_id": fy.id}).get_json()["item"]["status"] == "draft"
    assert client.post(f"{API}/reopen", json={"fy_id": fy.id}).status_code == 409


def test_without_assistant_sections_are_typed_by_hand(app, login_as, books):  # noqa: F811
    client = login_as()
    fy = books["fy"]
    item = client.get(f"{API}?fy_id={fy.id}").get_json()["item"]
    assert item["assistant"] is False
    resp = client.post(f"{API}/draft", json={"fy_id": fy.id})
    assert resp.status_code == 409 and "à la main" in resp.get_json()["error"]["message"]
    assert client.put(f"{API}/sections/methodes", json={"fy_id": fy.id, "body_html": "<p>PCG.</p>"}).status_code == 200


def test_accountant_reads_only(app, login_as, books):  # noqa: F811
    client = login_as(role="accountant")
    fy = books["fy"]
    assert client.get(f"{API}?fy_id={fy.id}").status_code == 200
    assert client.put(f"{API}/sections/methodes", json={"fy_id": fy.id, "body_html": "<p>x</p>"}).status_code == 403


def test_refusal_writes_nothing(farm):
    farm["fake"].stop = "refusal"
    resp = farm["client"].post(f"{API}/draft", json={"fy_id": farm["fy"].id})
    assert resp.status_code == 502 and AnnexSection.query.count() == 0


def test_plaquette_contains_the_validated_annex_and_archive_requires_it(app, farm):
    client, fy = farm["client"], farm["fy"]
    client.put(f"{API}/sections/methodes", json={"fy_id": fy.id, "body_html": "<p>Méthode du coût historique.</p>"})
    with app.test_request_context():
        toc = [t for _l, t, _p in fitz.open(stream=plaquette.render(fy, [], "agri"), filetype="pdf").get_toc()]
    assert "Annexe" not in toc                                                                # brouillon : absente
    client.post(f"{API}/validate", json={"fy_id": fy.id})
    with app.test_request_context():
        pdf = fitz.open(stream=plaquette.render(fy, ["balance"], "agri"), filetype="pdf")
    toc = {t: p for _l, t, p in pdf.get_toc()}
    assert list(toc)[-2:] == ["Annexe", "Balance"]
    page = pdf[toc["Annexe"] - 1].get_text()
    assert "Méthode du coût historique." in page and f"Page {toc['Annexe']} / {pdf.page_count}" in page
    assert "assistant" not in page.lower()                                                    # pas de marque
    assert "Annexe" in pdf[1].get_text()                                                       # sommaire
    # archivage : annexe validée exigée sauf case cochée
    fy.status = FY_CLOSED
    db.session.commit()
    client.post(f"{API}/reopen", json={"fy_id": fy.id})
    resp = client.post("/api/v1/reports/plaquette/archive", json={"fy_id": fy.id})
    assert resp.status_code == 422
    client.post(f"{API}/validate", json={"fy_id": fy.id})
    assert client.post("/api/v1/reports/plaquette/archive", json={"fy_id": fy.id}).status_code == 200
    resp = client.post(f"{API}/reopen", json={"fy_id": fy.id})
    assert resp.status_code == 409 and "archivée" in resp.get_json()["error"]["message"]
    years = {y["id"]: y for y in client.get("/api/v1/fiscal-years").get_json()["items"]}
    assert years[fy.id]["plaquette"] == "archived"


def test_fiscal_year_step(farm):
    client, fy = farm["client"], farm["fy"]
    years = {y["id"]: y for y in client.get("/api/v1/fiscal-years").get_json()["items"]}
    assert years[fy.id]["plaquette"] is None
    fy.status = FY_CLOSED
    db.session.commit()
    years = {y["id"]: y for y in client.get("/api/v1/fiscal-years").get_json()["items"]}
    assert years[fy.id]["plaquette"] == "to_archive"
