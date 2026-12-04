"""Registre des emprunts (F7a, claudedocs/design_emprunts.md) : calcul du tableau, différés, tableau de la banque,
rapprochement avec la comptabilité, API."""
from datetime import date

import pytest

from app.extensions import db
from app.models import Account, FiscalYear, Journal, JournalEntry, JournalLine, Loan
from app.services import loans

API = "/api/v1/loans"


@pytest.fixture()
def ledger(app):
    fy = FiscalYear(label="2025", start_date=date(2025, 1, 1), end_date=date(2025, 12, 31))
    accounts = {c: Account(code=c, label=l, account_type=t) for c, l, t in (
        ("164", "Emprunts auprès des établissements de crédit", "LIABILITY"), ("6611", "Intérêts des emprunts", "EXPENSE"),
        ("616", "Assurances", "EXPENSE"), ("512", "Banque", "ASSET"), ("606", "Achats", "EXPENSE"))}
    journal = Journal(code="BQ", label="Banque")
    db.session.add_all([fy, journal, *accounts.values()])
    db.session.commit()
    return {"fy": fy, "accounts": accounts, "journal": journal}


def _data(ledger, **over):
    a = ledger["accounts"]
    return {"label": "Tracteur", "lender": "Crédit Agricole", "principal_cents": 1_200_000, "rate_percent": "3,6",
            "period": "month", "duration_periods": 12, "start_date": "2025-01-15", "account_id": a["164"].id,
            "interest_account_id": a["6611"].id, **over}


def _book(ledger, day, lines):
    e = JournalEntry(fiscal_year_id=ledger["fy"].id, journal_id=ledger["journal"].id, entry_date=day, reference="E",
                     description="E", is_balanced=True)
    db.session.add(e)
    db.session.flush()
    db.session.add_all([JournalLine(entry_id=e.id, account_id=ledger["accounts"][c].id, debit_cents=d, credit_cents=k)
                        for c, d, k in lines])
    db.session.commit()


def test_constant_annuity_schedule(ledger):
    loan = loans.save(None, _data(ledger))
    rows = loan.installments
    assert len(rows) == 12 and rows[0].due_date == date(2025, 2, 15) and rows[-1].due_date == date(2026, 1, 15)
    assert rows[0].interest_cents == 3600                        # 12 000 € × 0,3 %
    assert {r.principal_cents + r.interest_cents for r in rows[:-1]} == {101_961}   # échéance constante 1 019,61 €
    assert sum(r.principal_cents for r in rows) == 1_200_000 and rows[-1].remaining_cents == 0


def test_linear_zero_rate_and_month_ends(ledger):
    loan = loans.save(None, _data(ledger, method="linear", rate_percent="0", duration_periods=7,
                                  first_due_date="2025-01-31", principal_cents=100_000))
    rows = loan.installments
    assert [r.due_date for r in rows[:3]] == [date(2025, 1, 31), date(2025, 2, 28), date(2025, 3, 31)]
    assert [r.principal_cents for r in rows] == [14_286] * 6 + [14_284]
    assert all(r.interest_cents == 0 for r in rows)


def test_deferrals(ledger):
    partial = loans.save(None, _data(ledger, deferral_periods=2, duration_periods=14))
    assert [(r.principal_cents, r.interest_cents) for r in partial.installments[:2]] == [(0, 3600), (0, 3600)]
    assert partial.installments[2].principal_cents + partial.installments[2].interest_cents == 101_961
    total = loans.save(None, _data(ledger, label="Bâtiment", deferral_periods=2, deferral_kind="total",
                                   duration_periods=14, insurance_rate_percent="0,36"))
    first, second = total.installments[:2]
    assert (first.principal_cents, first.interest_cents, first.insurance_cents) == (0, 0, 360)
    assert first.remaining_cents == 1_203_600 and second.remaining_cents == 1_207_211    # intérêts capitalisés
    assert sum(r.principal_cents for r in total.installments) == 1_207_211


def test_validation(ledger):
    with pytest.raises(loans.LoanError) as err:
        loans.save(None, _data(ledger, account_id=ledger["accounts"]["606"].id))
    assert err.value.field == "account_id"
    with pytest.raises(loans.LoanError) as err:
        loans.save(None, _data(ledger, deferral_periods=12))
    assert err.value.field == "deferral_periods"
    with pytest.raises(loans.LoanError) as err:
        loans.save(None, _data(ledger, first_due_date="2025-01-01"))
    assert err.value.field == "first_due_date"


def test_bank_schedule_is_kept_until_back_to_computed(ledger):
    loan = loans.save(None, _data(ledger, principal_cents=300_000, duration_periods=3))
    text = ("Date\tCapital\tIntérêts\tAssurance\tRestant dû\n"
            "15/02/2025\t995,00\t9,00\t1,50\t2 005,00\n"
            "15/03/2025\t998,00\t6,00\t1,50\t1 007,00\n"
            "2025-04-15\t1 001.00\t3.00\t1.50\t0\n")
    warnings = loans.import_bank_schedule(loan, text)
    assert warnings == ["Ligne 4 : restant dû de la banque 0.00 €, calculé 6.00 € (celui de la banque est retenu).",
                        "Capital du tableau 2994.00 € ; capital de la fiche 3000.00 €."]
    assert loan.schedule_source == "bank" and [i.principal_cents for i in loan.installments] == [99_500, 99_800, 100_100]
    assert loan.installments[0].remaining_cents == 200_500        # restant dû de la banque retenu
    loans.save(loan, {**loans.payload(loan), "account_id": loan.account_id, "label": "Tracteur JD"})
    assert loan.installments[0].principal_cents == 99_500          # la fiche modifiée ne recalcule pas un tableau importé
    loans.back_to_computed(loan)
    assert loan.schedule_source == "computed" and sum(i.principal_cents for i in loan.installments) == 300_000
    with pytest.raises(loans.LoanError):
        loans.parse_bank_schedule("15/02/2025;10;1\n01/02/2025;10;1", 2000)


def test_reconciliation(ledger):
    loan = loans.save(None, _data(ledger))
    db.session.commit()
    _book(ledger, date(2025, 1, 15), [("512", 1_200_000, 0), ("164", 0, 1_200_000)])
    paid = [i for i in loan.installments if i.due_date.year == 2025]
    _book(ledger, date(2025, 12, 15), [("164", sum(i.principal_cents for i in paid[:-1]), 0),
                                       ("6611", sum(i.interest_cents for i in paid), 0),
                                       ("512", 0, sum(i.principal_cents for i in paid[:-1]) + sum(i.interest_cents for i in paid))])
    result = loans.reconciliation(ledger["fy"])
    (capital,), (interest,) = result["capital"], result["interest"]
    assert capital["schedule_cents"] == loans.remaining_at(loan, date(2025, 12, 31)) == paid[-1].remaining_cents
    assert capital["gap_cents"] == paid[-1].principal_cents       # dernière échéance de l'exercice non passée
    assert interest["gap_cents"] == 0 and interest["loans"] == ["Tracteur"]
    assert loans.remaining_at(loan, date(2025, 1, 1)) == 0       # pas encore débloqué


def test_api(login_as, ledger):
    client = login_as()
    created = client.post(API, json=_data(ledger))
    assert created.status_code == 201
    item = created.get_json()["item"]
    assert len(item["installments"]) == 12 and item["totals"]["principal_cents"] == 1_200_000
    bad = client.post(API, json=_data(ledger, label=""))
    assert bad.status_code == 422 and "label" in bad.get_json()["error"]["fields"]
    listed = client.get(API).get_json()
    assert listed["items"][0]["label"] == "Tracteur" and listed["reconciliation"]["capital"][0]["account"]["code"] == "164"
    assert listed["meta"]["loan_accounts"][0]["label"].startswith("164")
    patched = client.patch(f"{API}/{item['id']}", json={"duration_periods": 24}).get_json()["item"]
    assert len(patched["installments"]) == 24
    preview = client.post(f"{API}/{item['id']}/bank-schedule", json={"text": "15/02/2025;12000;36", "dry_run": True})
    assert preview.get_json()["count"] == 1 and db.session.get(Loan, item["id"]).schedule_source == "computed"
    done = client.post(f"{API}/{item['id']}/bank-schedule", json={"text": "15/02/2025;12000;36"}).get_json()
    assert done["item"]["schedule_source"] == "bank"
    assert client.post(f"{API}/{item['id']}/computed-schedule").get_json()["item"]["schedule_source"] == "computed"
    assert client.delete(f"{API}/{item['id']}").status_code == 200 and Loan.query.count() == 0


# ------------------------------------------------------------------ échéancier pluriannuel (F7b)

def test_schedule_edition(ledger):
    from app.services.editions import editions, render_pdf, render_tabular
    loans.save(None, _data(ledger, duration_periods=36, insurance_cents=500))               # moyen terme
    loans.save(None, _data(ledger, label="Court", principal_cents=60_000, duration_periods=6, rate_percent="0"))
    loans.save(None, _data(ledger, label="Soldé", start_date="2023-01-01", duration_periods=12))   # hors exercice
    db.session.commit()
    doc = editions.build("echeancier", ledger["fy"], None, {}, "asso")
    capital, charges, gap = doc.blocks
    assert [s.title for s in capital.sections[:2]] == ["Emprunts à moyen et long terme", "Emprunts à court terme"]
    long_row = capital.sections[0].rows[0].cells
    assert long_row["label"] == "Tracteur — Crédit Agricole" and long_row["begin_cents"] == 1_200_000
    assert long_row["y0"] + long_row["y1"] + long_row["y2"] + long_row["y3"] == 1_200_000 and long_row["rest_cents"] == 0
    assert capital.sections[1].rows[0].cells["y0"] == 60_000
    total = capital.sections[-1].rows[0].cells
    assert total["principal_cents"] == 1_260_000
    interest, insurance, summary = charges.sections
    assert [interest.title, insurance.title, summary.title] == ["Intérêts", "Assurance", "Annuités totales"]
    assert insurance.footer[0].cells["y0"] == 11 * 500                                    # 11 échéances en 2025
    annuities = summary.rows[-1].cells
    assert annuities["label"] == "Annuités" and annuities["y0"] == (
        total["y0"] + interest.footer[0].cells["y0"] + insurance.footer[0].cells["y0"])
    assert gap.title == "Rapprochement au 31/12/2025" and "1 compte" in doc.subtitle    # rien n'est comptabilisé
    assert render_pdf.render(doc)[:4] == b"%PDF" and render_tabular.render_xlsx(doc)


def test_schedule_in_plaquette_only_with_loans(ledger):
    from app.services.editions import plaquette
    titles = [t for t, *_ in plaquette._statements(ledger["fy"], "asso")]
    assert "Échéancier des emprunts" not in titles
    loans.save(None, _data(ledger))
    db.session.commit()
    titles = [t for t, *_ in plaquette._statements(ledger["fy"], "asso")]
    assert titles[titles.index("Simulation des amortissements") + 1] == "Échéancier des emprunts"
