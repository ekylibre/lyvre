"""Éditions du lot D (F5) : journaux, balance âgée, liste des immobilisations, simulation des amortissements.
Le détail des stocks est testé avec l'inventaire (tests/api/test_stock_inventory.py)."""
import csv
import io
from datetime import date

import pytest

from app.extensions import db
from app.models import Account, Asset, Entity, FiscalYear, Journal, JournalEntry, JournalLine
from app.services import ledger_guard, lettering
from app.services.editions import editions


@pytest.fixture()
def books(app):
    fy = FiscalYear(label="2025", start_date=date(2025, 1, 1), end_date=date(2025, 12, 31))
    journals = {c: Journal(code=c, label=l) for c, l in (("VE", "Ventes"), ("AC", "Achats"), ("BQ", "Banque"))}
    accounts = {c: Account(code=c, label=l, account_type=t) for c, l, t in (
        ("411001", "Client Dupont", "TIERS"), ("411", "Clients", "TIERS"), ("401001", "Fournisseur Coop", "TIERS"),
        ("706", "Prestations", "REVENUE"), ("606", "Achats", "EXPENSE"), ("512", "Banque", "ASSET"),
        ("2154", "Matériel industriel", "ASSET"), ("28154", "Amortissements du matériel", "ASSET"))}
    martin = Entity(name="Martin")
    db.session.add_all([fy, *journals.values(), *accounts.values(), martin])
    db.session.flush()
    a, j = {c: x.id for c, x in accounts.items()}, {c: x.id for c, x in journals.items()}

    def entry(journal, day, ref, lines, number=None):
        e = JournalEntry(fiscal_year_id=fy.id, journal_id=j[journal], entry_date=day, reference=ref,
                         description=ref, is_balanced=True)
        db.session.add(e)
        db.session.flush()
        made = [JournalLine(entry_id=e.id, account_id=a[code], debit_cents=d, credit_cents=c, entity_id=ent)
                for code, d, c, ent in lines]
        db.session.add_all(made)
        db.session.flush()
        if number:
            with ledger_guard.allow("validation"):
                e.validation_number = number
                db.session.flush()
        return made

    entry("VE", date(2025, 3, 10), "F1", [("411001", 12000, 0, None), ("706", 0, 12000, None)], number=1)
    entry("VE", date(2025, 11, 20), "F2", [("411001", 5000, 0, None), ("706", 0, 5000, None)], number=2)
    entry("VE", date(2025, 12, 15), "F3", [("411", 3000, 0, martin.id), ("706", 0, 3000, None)])
    paid = entry("VE", date(2025, 2, 1), "F0", [("411001", 7000, 0, None), ("706", 0, 7000, None)], number=3)
    pay = entry("BQ", date(2025, 2, 20), "R0", [("512", 7000, 0, None), ("411001", 0, 7000, None)], number=1)
    entry("AC", date(2025, 10, 5), "A1", [("606", 4000, 0, None), ("401001", 0, 4000, None)], number=1)
    db.session.commit()
    lettering.letter([paid[0], pay[1]])
    db.session.commit()
    return {"fy": fy, "accounts": accounts, "journals": journals}


def _build(edition, books, **params):
    return editions.build(edition, books["fy"], None, params, "asso")


# ------------------------------------------------------------------ journaux

def test_journals_totals_per_entry_and_journal(books):
    doc = _build("journaux", books)
    sections = doc.blocks[0].sections
    assert [s.key for s in sections[:-1]] == ["AC", "BQ", "VE"]
    ve = sections[2]
    assert [r.cells["number"] for r in ve.rows if r.kind == "row"][:2] == ["VE000003", "VE000003"]   # par date
    groups = [r for r in ve.rows if r.kind == "group"]
    assert len(groups) == 4 and groups[0].cells == {"label": "Total écriture F0", "debit_cents": 7000, "credit_cents": 7000}
    assert any(r.cells["number"] == "Brouillard" for r in ve.rows if r.kind == "row")
    assert ve.footer[0].cells == {"label": "Total journal VE", "debit_cents": 27000, "credit_cents": 27000}
    assert sections[-1].rows[0].cells == {"label": "Total général", "debit_cents": 38000, "credit_cents": 38000}


def test_journals_filter_and_centralization(books):
    ve = books["journals"]["VE"].id
    doc = _build("journaux", books, journal_id=str(ve), centralized="1", start="2025-03-01")
    assert doc.title == "Journal centralisateur" and doc.filename.endswith("_ve")
    rows = doc.blocks[0].sections[0].rows
    assert [(r.cells["label"], r.cells["debit_cents"]) for r in rows] == [
        ("Mars 2025", 12000), ("Novembre 2025", 5000), ("Décembre 2025", 3000)]
    assert doc.subtitle == "Du 01/03/2025 au 31/12/2025"
    for bad in ({"start": "2024-12-01"}, {"journal_id": "999"}, {"start": "2025-06-01", "end": "2025-05-01"}):
        with pytest.raises(editions.EditionError):
            _build("journaux", books, **bad)


# ------------------------------------------------------------------ balance âgée

def test_aged_balance_buckets_and_lettering(books):
    doc = _build("balance-agee", books, as_of="2025-12-31")
    clients, suppliers = doc.blocks
    rows = {r.cells["label"]: r.cells for r in clients.sections[0].rows if r.kind == "row"}
    assert set(rows) == {"Client Dupont", "Martin"}                     # F0 lettrée : soldée
    assert rows["Client Dupont"]["older"] == 12000 and rows["Client Dupont"]["d60"] == 5000
    assert rows["Martin"]["d30"] == 3000 and rows["Martin"]["code"] == "411"   # compte collectif : par fiche
    assert clients.sections[0].rows[-1].cells["total"] == 20000
    supplier = suppliers.sections[0].rows[0].cells
    assert supplier["label"] == "Fournisseur Coop" and supplier["d90"] == 4000      # 87 jours, sens créditeur


def test_aged_balance_uses_invoice_due_date_and_as_of(books, monkeypatch):
    from app.services.editions import registers
    entry = JournalEntry.query.filter_by(reference="F2").one()
    monkeypatch.setattr(registers, "_due_dates", lambda ids: {entry.id: date(2026, 1, 20)} if entry.id in ids else {})
    rows = {r.cells["label"]: r.cells for r in _build("balance-agee", books).blocks[0].sections[0].rows if r.kind == "row"}
    assert rows["Client Dupont"]["not_due"] == 5000
    early = {r.cells["label"]: r.cells for r in _build("balance-agee", books, as_of="2025-06-30").blocks[0].sections[0].rows
             if r.kind == "row"}
    assert set(early) == {"Client Dupont"} and early["Client Dupont"]["older"] == 12000      # 112 jours


# ------------------------------------------------------------------ immobilisations

@pytest.fixture()
def fleet(books):
    acc = books["accounts"]
    tractor = Asset(label="Tracteur", account_id=acc["2154"].id, depreciation_account_id=acc["28154"].id,
                    acquired_on=date(2023, 1, 1), in_service_date=date(2023, 1, 1), acquisition_cents=1200000,
                    method="linear", duration_months=60, status="in_use")
    press = Asset(label="Presse", account_id=acc["2154"].id, acquired_on=date(2025, 7, 1),
                  in_service_date=date(2025, 7, 1), acquisition_cents=600000, method="linear", duration_months=120,
                  status="sold", disposal_date=date(2025, 11, 30))
    db.session.add_all([tractor, press])
    db.session.commit()
    return {"tractor": tractor, "press": press}


def test_fixed_assets_register(books, fleet):
    acc, fy = books["accounts"], books["fy"]
    entry = JournalEntry(fiscal_year_id=fy.id, journal_id=books["journals"]["AC"].id, entry_date=date(2025, 1, 2),
                         reference="IMMO", description="Matériel", is_balanced=True)
    db.session.add(entry)
    db.session.flush()
    db.session.add_all([JournalLine(entry_id=entry.id, account_id=acc["2154"].id, debit_cents=1500000, credit_cents=0),
                        JournalLine(entry_id=entry.id, account_id=acc["512"].id, debit_cents=0, credit_cents=1500000)])
    db.session.commit()
    doc = _build("immobilisations", books)
    section = doc.blocks[0].sections[0]
    assert section.title.startswith("2154")
    tractor = next(r.cells for r in section.rows if r.cells["label"] == "Tracteur")
    assert tractor["prior_cents"] == 480000 and tractor["year_cents"] == 240000 and tractor["net_cents"] == 480000
    assert tractor["duration"] == "5 ans" and tractor["rate"] == "20,00 %" and tractor["method"] == "L"
    press = next(r.cells for r in section.rows if r.cells["label"].startswith("Presse"))
    assert press["label"] == "Presse — cédée le 30/11/2025"
    assert section.footer[0].cells["acquisition_cents"] == 1800000
    assert doc.blocks[0].sections[-1].rows[0].cells["acquisition_cents"] == 1800000
    gaps = doc.blocks[1]                      # 15 000 € en comptabilité, 12 000 € au registre (presse cédée)
    assert gaps.title == "Rapprochement avec la comptabilité" and "diffère" in doc.subtitle
    assert gaps.sections[0].rows[0].cells == {"code": "2154", "label": "Matériel industriel", "register_cents": 1200000,
                                              "ledger_cents": 1500000, "gap_cents": 300000}


def test_depreciation_plan_over_six_years(books, fleet):
    doc = _build("amortissements", books)
    titles = [c.title for c in doc.blocks[0].columns]
    assert titles[2:] == ["2025", "2026", "2027", "2028", "2029", "2030"]
    tractor = next(r.cells for r in doc.blocks[0].sections[0].rows if r.cells["label"] == "Tracteur")
    assert [tractor[f"y{i}"] for i in range(6)] == [240000, 240000, 240000, 0, 0, 0]       # 2023 à 2027
    assert tractor["net_start_cents"] == 720000
    register = next(r.cells for r in _build("immobilisations", books).blocks[0].sections[0].rows
                    if r.cells["label"] == "Tracteur")
    assert tractor["y0"] == register["year_cents"]


# ------------------------------------------------------------------ API et écran

@pytest.mark.parametrize("edition", ["journaux", "balance-agee", "immobilisations", "amortissements"])
@pytest.mark.parametrize("fmt", ["pdf", "xlsx", "ods", "csv"])
def test_every_new_edition_in_every_format(login_as, books, fleet, edition, fmt):
    resp = login_as().get(f"/api/v1/reports/{edition}/export.{fmt}?fy_id={books['fy'].id}")
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    assert resp.headers["Content-Disposition"].startswith(f'attachment; filename="{edition}_test_2025')


def test_view_is_the_exported_document(login_as, books):
    client = login_as()
    fy_id = books["fy"].id
    body = client.get(f"/api/v1/reports/journaux/view?fy_id={fy_id}&centralized=1").get_json()
    item = body["item"]
    assert item["title"] == "Journal centralisateur" and item["status"] == "PROVISOIRE"
    assert [c["key"] for c in item["blocks"][0]["columns"]] == ["label", "debit_cents", "credit_cents"]
    assert item["blocks"][0]["sections"][-1]["rows"][0]["cells"]["debit_cents"] == 38000
    assert [j["label"] for j in body["meta"]["journals"]] == ["AC — Achats", "BQ — Banque", "VE — Ventes"]
    csv_rows = list(csv.reader(io.StringIO(client.get(f"/api/v1/reports/journaux/export.csv?fy_id={fy_id}&centralized=1")
                                         .data.decode("utf-8-sig")), delimiter=";"))
    assert csv_rows[-1][-2:] == ["380,00", "380,00"]
    assert client.get(f"/api/v1/reports/journaux/view?fy_id={fy_id}&start=2030-01-01").status_code == 404
    assert client.get(f"/api/v1/reports/balance/view?fy_id={fy_id}").status_code == 404
    assert client.get(f"/api/v1/reports/stocks/view?fy_id={fy_id}").status_code == 404      # pas agricole


def test_hub_lists_the_new_editions(login_as, books):
    items = login_as().get(f"/api/v1/reports/?fy_id={books['fy'].id}").get_json()["items"]
    keys = [i["key"] for i in items]
    assert keys[-5:] == ["journaux", "balance-agee", "immobilisations", "amortissements", "echeancier"] and "stocks" not in keys
    card = next(i for i in items if i["key"] == "journaux")
    assert card["url"] == "/reports/editions/journaux"
    assert [e["format"] for e in card["exports"]] == ["pdf", "xlsx", "ods", "csv"]
