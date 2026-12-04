"""Plaquette des comptes annuels (lot E, F6) : un PDF, sommaire paginé, états à l'euro, archivage figé."""
import hashlib
import os
from datetime import date

import fitz
import pytest

from app.extensions import db
from app.models import FiscalYear
from app.models.fiscal_year import FY_CLOSED
from app.services.editions import editions, plaquette
from app.services.editions.render_pdf import euros
from test_editions_registers import books  # noqa: F401  (fixture du lot D)


def _pdf(content):
    return fitz.open(stream=content, filetype="pdf")


def test_euros_without_cents():
    assert euros(123456789, whole=True) == "1 234 568"
    assert euros(149, whole=True) == "1" and euros(150, whole=True) == "2"
    assert euros(0, whole=True) == "" and euros(0, strong=True, whole=True) == "0"
    assert euros(-20, whole=True) == "" and euros(-20, strong=True, whole=True) == "0"


def test_detailed_income_by_account(books):
    doc = editions.build("compte-de-resultat-detaille", books["fy"], None, {}, "asso")
    sections = doc.blocks[0].sections
    assert [s.key for s in sections if s.key] == ["70", "60"]
    assert sections[0].rows[0].cells["code"] == "706" and sections[0].rows[0].cells["n"] == 27000
    totals = [s.rows[0].cells for s in sections if not s.key]
    assert [t["n"] for t in totals] == [27000, 4000, 23000]
    assert totals[-1]["label"] == "Résultat de l'exercice (bénéfice)"


def test_statement_variation_and_turnover_share(books):
    fy = books["fy"]
    prev = FiscalYear(label="2024", start_date=date(2024, 1, 1), end_date=date(2024, 12, 31))
    db.session.add(prev)
    db.session.commit()
    doc = editions.build("sig", fy, prev, {"variation": "1"}, "asso")
    keys = [c.key for c in doc.blocks[0].columns]
    assert keys == ["label", "n", "ratio", "p", "var", "var_pct"]
    rows = {r.cells["label"]: r.cells for r in doc.blocks[0].sections[0].rows}
    assert rows["Production vendue"]["ratio"] == "100,0 %" and rows["Production vendue"]["var"] == 27000
    assert rows["Production vendue"]["var_pct"] == ""                       # pas de base en N-1
    plain = editions.build("sig", fy, prev, {}, "asso")
    assert [c.key for c in plain.blocks[0].columns] == ["label", "n", "p"]   # l'écran ne change pas


def test_plaquette_pages_and_table_of_contents(app, books):
    with app.test_request_context():
        pdf = _pdf(plaquette.render(books["fy"], ["balance"], "asso"))
        toc = {title: page for _l, title, page in pdf.get_toc()}
        assert list(toc)[:4] == ["Couverture", "Sommaire", "Identification", "Compte de résultat"]
        assert toc["Compte de résultat"] == 4 and list(toc)[-1] == "Balance"
        total = pdf.page_count
        assert f"Page 1 / {total}" in pdf[0].get_text() and "PROVISOIRE" in pdf[0].get_text().upper()
        summary = pdf[1].get_text()
        assert all(t in summary for t in toc if t not in ("Couverture", "Sommaire"))
        for title, page in toc.items():
            assert f"Page {page} / {total}" in pdf[page - 1].get_text(), title
        detailed = pdf[toc["Compte de résultat détaillé"] - 1].get_text()
        assert "270" in detailed and "270,00" not in detailed                   # états à l'euro
        assert "270,00" in pdf[toc["Balance"] - 1].get_text()                    # pages optionnelles au centime


def test_parse_options():
    assert plaquette.parse_options("journaux,balance") == ["balance", "journaux"]
    assert plaquette.parse_options("") == []
    with pytest.raises(plaquette.PlaquetteError):
        plaquette.parse_options("bilan")


def test_api_download_and_hub(login_as, books):
    client = login_as()
    fy_id = books["fy"].id
    body = client.get(f"/api/v1/reports/plaquette?fy_id={fy_id}").get_json()["item"]
    assert body["mention"] == "Provisoire" and not body["archived"] and not body["can_archive"]
    assert body["statements"][:2] == ["Compte de résultat", "Bilan"]
    resp = client.get(f"/api/v1/reports/plaquette.pdf?fy_id={fy_id}&options=journaux")
    assert resp.status_code == 200 and resp.mimetype == "application/pdf"
    assert resp.headers["Content-Disposition"] == 'attachment; filename="plaquette_test_2025.pdf"'
    assert "Journaux" in [t for _l, t, _p in _pdf(resp.data).get_toc()]
    assert client.get(f"/api/v1/reports/plaquette.pdf?fy_id={fy_id}&options=bilan").status_code == 422
    card = next(i for i in client.get(f"/api/v1/reports/?fy_id={fy_id}").get_json()["items"] if i["key"] == "plaquette")
    assert card["url"] == "/reports/plaquette" and card["exports"][0]["format"] == "pdf"


def test_archive_is_admin_only(login_as, books):
    resp = login_as().post("/api/v1/reports/plaquette/archive", json={"fy_id": books["fy"].id, "without_annex": True})
    assert resp.status_code == 403


def test_archive_after_final_close_then_frozen(app, login_as, books):
    fy = books["fy"]
    client = login_as(role="admin")
    payload = {"fy_id": fy.id, "without_annex": True, "options": "balance"}
    assert client.post("/api/v1/reports/plaquette/archive", json=payload).status_code == 409    # pas clôturé
    fy.status = FY_CLOSED
    db.session.commit()
    assert client.get(f"/api/v1/reports/plaquette?fy_id={fy.id}").get_json()["item"]["mention"] == "À archiver"
    resp = client.post("/api/v1/reports/plaquette/archive", json={**payload, "without_annex": False})
    assert resp.status_code == 422                                                              # F6.9
    resp = client.post("/api/v1/reports/plaquette/archive", json=payload)
    assert resp.status_code == 200, resp.get_json()
    db.session.refresh(fy)
    assert fy.plaquette_options == "balance" and fy.plaquette_path.endswith("plaquette_test_2025.pdf")
    item = client.get(f"/api/v1/reports/plaquette?fy_id={fy.id}").get_json()["item"]
    assert item["archived"] and item["mention"] is None and item["options"] == ["balance"]
    served = client.get(f"/api/v1/reports/plaquette.pdf?fy_id={fy.id}&options=journaux").data
    assert hashlib.sha256(served).hexdigest() == fy.plaquette_sha256                         # figée, telle quelle
    assert "PROVISOIRE" not in _pdf(served)[0].get_text().upper()
    assert client.post("/api/v1/reports/plaquette/archive", json=payload).status_code == 409    # déjà archivée
    with open(os.path.join(app.instance_path, fy.plaquette_path), "ab") as fh:
        fh.write(b"%")
    assert client.get(f"/api/v1/reports/plaquette.pdf?fy_id={fy.id}").status_code == 409       # altérée
