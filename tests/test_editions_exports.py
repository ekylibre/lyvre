"""Exports des éditions comptables (lot B, claudedocs/design_editions_exports.md) : pagination et reports, PDF,
tableurs, API (droits, formats, anciennes adresses)."""
import csv
import io
from datetime import date

import fitz
import pytest
from openpyxl import load_workbook

from app.extensions import db
from app.models import Account, FiscalYear, Journal, JournalEntry, JournalLine
from app.services.editions import editions, paginate, render_pdf, render_tabular
from app.services.editions.model import Block, Column, Row, Section


@pytest.fixture()
def books(app):
    """Exercice 2025 : 60 comptes fournisseurs (une balance sur plusieurs pages), un compte de charges très
    mouvementé (un grand livre coupé entre deux pages)."""
    fy = FiscalYear(label="2025", start_date=date(2025, 1, 1), end_date=date(2025, 12, 31))
    journal = Journal(code="AC", label="Achats")
    expense = Account(code="606", label="Achats non stockés", account_type="EXPENSE")
    suppliers = [Account(code=f"401{i:03d}", label=f"Fournisseur {i}", account_type="LIABILITY") for i in range(60)]
    db.session.add_all([fy, journal, expense, *suppliers])
    db.session.flush()
    for i, supplier in enumerate(suppliers):
        entry = JournalEntry(fiscal_year_id=fy.id, journal_id=journal.id, entry_date=date(2025, 1 + i % 12, 1),
                             reference=f"F{i:03d}", description=f"Facture {i}", is_balanced=True)
        db.session.add(entry)
        db.session.flush()
        db.session.add_all([JournalLine(entry_id=entry.id, account_id=expense.id, debit_cents=1000 + i, credit_cents=0),
                            JournalLine(entry_id=entry.id, account_id=supplier.id, debit_cents=0, credit_cents=1000 + i)])
    db.session.commit()
    return {"fy": fy, "expense": expense, "suppliers": suppliers}


# ------------------------------------------------------------------ pagination

def _carry_rows(pages, label):
    return [next(r for r in page if r.kind == "carry" and r.cells["label"] == label) for page in pages
            if any(r.kind == "carry" and r.cells["label"] == label for r in page)]


def test_page_carry_matches_from_page_to_page(books):
    doc = editions.build("balance", books["fy"], None, {}, "asso")
    pages = paginate.paginate(doc.blocks[0], 20)
    assert len(pages) >= 3
    out, back = _carry_rows(pages, "À reporter"), _carry_rows(pages, "Report")
    assert len(out) == len(back) == len(pages) - 1
    def amounts(row):
        return {k: v for k, v in row.cells.items() if k != "label"}
    assert all(amounts(o) == amounts(b) for o, b in zip(out, back))
    lines_before = [r for r in pages[0] if r.carry]
    assert out[0].cells["credit_cents"] == sum(r.cells["credit_cents"] for r in lines_before)
    assert pages[-1][-1].cells["label"] == "Total général"            # pas d'« À reporter » en dernière page


def test_section_carry_repeats_the_band_and_the_prior_cumul(books):
    doc = editions.build("grand-livre", books["fy"], None, {"account_id": str(books["expense"].id)}, "asso")
    pages = paginate.paginate(doc.blocks[0], 25)
    assert len(pages) == 3
    second = pages[1]
    assert second[0].kind == "band" and second[1].cells["label"] == "Cumul antérieur"
    previous_rows = [r for r in pages[0] if r.kind == "row"]
    assert second[1].cells["debit_cents"] == sum(r.cells["debit_cents"] for r in previous_rows)
    assert second[1].cells["running_cents"] == previous_rows[-1].cells["running_cents"]
    assert [r.cells["label"] for r in pages[-1][-2:]] == ["Total mouvements", "Cumul à ce jour"]


def test_no_orphan_band_at_the_bottom_of_a_page():
    block = Block([Column("label", "Libellé"), Column("debit_cents", "Débit", "money")],
                  [Section(title=f"S{i}", key=str(i), rows=[Row("row", {"label": "x", "debit_cents": 1}, carry=True)])
                   for i in range(10)], carry="section")
    for page in paginate.paginate(block, 7):
        assert page[-1].kind != "band"


# ------------------------------------------------------------------ PDF

def test_pdf_pages_match_the_pagination(app, books):
    with app.test_request_context():
        doc = editions.build("balance", books["fy"], None, {"subtotals": "class,group"}, "asso")
        pdf = fitz.open(stream=render_pdf.render(doc), filetype="pdf")
        assert pdf.page_count == len(render_pdf.pages(doc)) >= 2
        first = pdf[0].get_text()
        assert "BALANCE" in first and "PROVISOIRE" in first and f"Page 1 / {pdf.page_count}" in first
        assert "À reporter" in first and "Report" in pdf[1].get_text()


def test_long_pdf_is_rendered_in_chunks_and_merged(app, books, monkeypatch):
    monkeypatch.setattr(render_pdf, "CHUNK_PAGES", 1)
    with app.test_request_context():
        doc = editions.build("grand-livre", books["fy"], None, {}, "asso")
        expected = len(render_pdf.pages(doc))
        pdf = fitz.open(stream=render_pdf.render(doc), filetype="pdf")
    assert pdf.page_count == expected >= 2
    assert f"Page {expected} / {expected}" in pdf[expected - 1].get_text()


# ------------------------------------------------------------------ tableurs

def test_csv_is_french_and_typed(books):
    doc = editions.build("balance", books["fy"], None, {}, "asso")
    content = render_tabular.render_csv(doc)
    assert content.startswith("﻿".encode())
    rows = list(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter=";"))
    assert rows[0] == ["Type", "Compte", "Libellé", "Débit", "Crédit", "Solde débiteur", "Solde créditeur"]
    assert rows[1][:3] == ["ligne", "401000", "Fournisseur 0"] and rows[1][4] == "10,00"
    total = rows[-1]
    assert total[0] == "total" and total[3] == total[4] == f"{sum(1000 + i for i in range(60)) / 100:.2f}".replace(".", ",")


def test_xlsx_numbers_dates_and_sections(books):
    doc = editions.build("grand-livre", books["fy"], None, {}, "asso")
    ws = load_workbook(io.BytesIO(render_tabular.render_xlsx(doc))).active
    header = [c.value for c in ws[5]]
    assert header[:2] == ["Compte", "Intitulé du compte"] and header[-1] == "Solde (débit +)"
    assert "Grand livre" in ws["A2"].value and "PROVISOIRE" in ws["A3"].value
    first = [c.value for c in ws[7]]                    # ligne 6 : bandeau du premier compte (401000)
    assert first[0] == "401000" and first[4].date() == date(2025, 1, 1) and first[-2] == 10.0
    assert ws.freeze_panes == "A6"


def test_ods_is_a_readable_spreadsheet(books):
    from odf.opendocument import load
    from odf.table import Table
    doc = editions.build("bilan", books["fy"], None, {}, "asso")
    ods = load(io.BytesIO(render_tabular.render_ods(doc)))
    assert [t.getAttribute("name") for t in ods.spreadsheet.getElementsByType(Table)] == ["Actif", "Passif"]


# ------------------------------------------------------------------ API

@pytest.mark.parametrize("edition", ["balance", "grand-livre", "bilan", "compte-de-resultat", "sig"])
@pytest.mark.parametrize("fmt", ["pdf", "xlsx", "ods", "csv"])
def test_every_edition_in_every_format(login_as, books, edition, fmt):
    resp = login_as().get(f"/api/v1/reports/{edition}/export.{fmt}?fy_id={books['fy'].id}")
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    assert resp.mimetype == render_tabular.MIMETYPES[fmt].split(";")[0]
    assert resp.headers["Content-Disposition"] == f'attachment; filename="{edition}_test_2025.{fmt}"'


def test_export_errors_and_rights(login_as, books):
    client = login_as()
    fy_id = books["fy"].id
    assert client.get(f"/api/v1/reports/journal/export.pdf?fy_id={fy_id}").status_code == 404
    assert client.get(f"/api/v1/reports/balance/export.docx?fy_id={fy_id}").status_code == 404
    assert client.get(f"/api/v1/reports/living-assets/export.pdf?fy_id={fy_id}").status_code == 404   # non agricole
    assert client.get(f"/api/v1/reports/grand-livre/export.csv?fy_id={fy_id}&account_id=99999").status_code == 404
    assert client.get(f"/api/v1/reports/balance/export.csv?fy_id={fy_id}&sort=drop").status_code == 422
    one = client.get(f"/api/v1/reports/grand-livre/export.csv?fy_id={fy_id}&account_id={books['expense'].id}")
    assert one.headers["Content-Disposition"].endswith('_2025_606.csv"')


def test_delivery_role_cannot_export(login_as, books):
    assert login_as(role="delivery").get(f"/api/v1/reports/balance/export.pdf?fy_id={books['fy'].id}").status_code == 403


def test_old_income_statement_urls_redirect(login_as, books):
    client = login_as()
    resp = client.get(f"/reports/compte-de-resultat.ods?fy_id={books['fy'].id}")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith(f"/api/v1/reports/compte-de-resultat/export.ods?fy_id={books['fy'].id}")


def test_hub_cards_offer_the_four_formats(login_as, books):
    items = login_as().get(f"/api/v1/reports/?fy_id={books['fy'].id}").get_json()["items"]
    balance = next(i for i in items if i["key"] == "balance")
    assert [e["format"] for e in balance["exports"]] == ["pdf", "xlsx", "ods", "csv"]
    assert balance["exports"][0]["url"] == f"/api/v1/reports/balance/export.pdf?fy_id={books['fy'].id}"
