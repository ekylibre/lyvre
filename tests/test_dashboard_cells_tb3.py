"""Cellules du lot TB3 (claudedocs/design_tableau_de_bord_parametrable.md § 4.2) : chacune montre la valeur de son écran
de détail (même service), sur des données fabriquées ; un réglage qui ne désigne plus rien rend la cellule
indisponible ; 12 mois glissants pour les graphiques."""
from datetime import date

import pytest

from app.extensions import db
from app.models import Account, BankAccount, BankTransaction, FiscalYear, Journal, JournalEntry, JournalLine, StockLine
from app.queries import dashboard as q
from app.services import bank_balance as bank_service
from app.services import stock_tax
from app.services.dashboard import catalog, layout
from app.services.dashboard.catalog import Context
from app.services.dashboard.cells import charts, finance

CTX = Context(chart="agri", bookkeeping="double", role="admin", has_bank_accounts=True, has_loans=True,
              has_activities=True)


@pytest.fixture()
def books(app):
    fy = FiscalYear(label="2026", start_date=date(2026, 1, 1), end_date=date(2026, 12, 31))
    accounts = {c: Account(code=c, label=c) for c in ("512000", "512100", "445710", "445660", "445670", "445510", "706000",
                                                      "601000", "310000", "603100", "164000")}
    journal = Journal(code="OD", label="Opérations diverses")
    db.session.add_all([fy, journal, *accounts.values()])
    db.session.flush()
    cic = BankAccount(label="CIC", account_id=accounts["512000"].id)
    ca = BankAccount(label="Crédit Agricole", account_id=accounts["512100"].id)
    db.session.add_all([cic, ca])
    db.session.flush()
    for i, (ba, day, cents) in enumerate([(cic, date(2026, 1, 10), 10000), (cic, date(2026, 3, 5), -2500),
                                           (ca, date(2026, 2, 1), 40000)]):
        db.session.add(BankTransaction(bank_account_id=ba.id, fitid=f"t{i}", transaction_date=day, amount_cents=cents))
    db.session.commit()
    return {"fy": fy, "a": accounts, "journal": journal, "cic": cic, "ca": ca}


def _entry(books, day, lines, source="MANUAL"):
    e = JournalEntry(fiscal_year_id=books["fy"].id, journal_id=books["journal"].id, entry_date=day, reference="E",
                     description="E", is_balanced=True, source=source)
    db.session.add(e)
    db.session.flush()
    db.session.add_all([JournalLine(entry_id=e.id, account_id=books["a"][c].id, debit_cents=d, credit_cents=k)
                        for c, d, k in lines])
    db.session.commit()


# ------------------------------------------------------------------ solde bancaire

def test_bank_balance_matches_the_accounts_screen(books):
    """Solde comptable (comme l'écran Comptes et caisses) et solde des relevés quand il y en a."""
    from app.services.cash import ledger_balance
    fy, cic = books["fy"], books["cic"]
    _entry(books, date(2026, 1, 10), [("512000", 9000, 0), ("706000", 0, 9000)])
    one = finance.bank_balance(CTX, fy, {"bank_account_id": cic.id})
    at = bank_service.balance_date(fy)
    assert one["cents"] == ledger_balance(cic.account_id, at) == 9000 and one["label"] == "CIC"
    assert one["bank_cents"] == bank_service.bank_balance(cic, fy)["balance_cents"] == 7500
    every = finance.bank_balance(CTX, fy, {})
    assert every["cents"] == 9000 and every["bank_cents"] == 47500 and every["count"] == 2 and every["label"] is None
    caisse = BankAccount(label="Caisse", kind="cash", account_id=books["a"]["512100"].id)
    db.session.add(caisse)
    db.session.commit()
    assert finance.bank_balance(CTX, fy, {"bank_account_id": caisse.id})["bank_cents"] is None   # pas de relevés


def test_bank_balance_of_a_deleted_account_is_unavailable(books):
    assert finance.bank_balance(CTX, books["fy"], {"bank_account_id": 999}) is None


def test_chart_bank_per_account(books):
    data = charts.chart_bank(CTX, books["fy"], {"bank_account_id": books["ca"].id})
    assert data["label"] == "Crédit Agricole"
    assert [m["solde"] for m in data["monthly"][:3]] == [0, 400, 400]
    assert [m["solde"] for m in charts.chart_bank(CTX, books["fy"], {})["monthly"][:3]] == [100, 500, 475]
    assert charts.chart_bank(CTX, books["fy"], {"bank_account_id": 999}) is None


# ------------------------------------------------------------------ TVA

def test_vat_due_is_collected_minus_credit(books):
    assert finance.vat_due(CTX, books["fy"], {}) is None                           # aucun mouvement
    _entry(books, date(2026, 2, 1), [("512000", 12000, 0), ("706000", 0, 10000), ("445710", 0, 2000)])
    _entry(books, date(2026, 2, 3), [("601000", 5000, 0), ("445660", 1000, 0), ("512000", 0, 6000)])
    pending = finance.vat_due(CTX, books["fy"], {})
    assert (pending["cents"], pending["declared_cents"], pending["pending_cents"]) == (1000, 0, 1000)
    # Déclaration liquidée : collectée et déductible soldées vers la TVA à décaisser.
    _entry(books, date(2026, 3, 15), [("445710", 2000, 0), ("445660", 0, 1000), ("445510", 0, 1000)])
    declared = finance.vat_due(CTX, books["fy"], {})
    assert (declared["cents"], declared["declared_cents"], declared["pending_cents"]) == (1000, 1000, 0)
    # Crédit de TVA à reporter : vient en déduction.
    _entry(books, date(2026, 3, 20), [("445670", 400, 0), ("512000", 0, 400)])
    assert finance.vat_due(CTX, books["fy"], {})["declared_cents"] == 600


# ------------------------------------------------------------------ stocks

def test_stock_shows_the_last_inventory(books):
    assert finance.stock(CTX, books["fy"], {}) is None
    a = books["a"]
    db.session.add(StockLine(fiscal_year_id=books["fy"].id, category="supplies", account_id=a["310000"].id,
                             variation_account_id=a["603100"].id, label="Engrais", quantity=10, value_cents=45000))
    db.session.commit()
    data = finance.stock(CTX, books["fy"], {})
    assert data["cents"] == stock_tax.totals(books["fy"])["accounting_cents"] and data["at"] == "2026-12-31"
    later = FiscalYear(label="2027", start_date=date(2027, 1, 1), end_date=date(2027, 12, 31))
    db.session.add(later)
    db.session.commit()
    assert finance.stock(CTX, later, {})["fiscal_year"] == "2026"                  # dernier inventaire saisi


# ------------------------------------------------------------------ emprunts

def test_loans_remaining_and_next_due(books):
    from app.services import loans as loan_service
    assert finance.loans(CTX, books["fy"], {}) is None
    loan = loan_service.save(None, {"label": "Tracteur", "principal_cents": 1_200_000, "rate_percent": "0",
                                    "period": "month", "duration_periods": 12, "start_date": "2026-01-15",
                                    "account_id": books["a"]["164000"].id})
    today = date(2026, 4, 20)
    data = finance.loans(CTX, books["fy"], {"loan_id": loan.id}, today=today)
    detail = loan_service.payload(loan, today=today)
    assert data["remaining_cents"] == detail["remaining_cents"] == 1_200_000 - 3 * 100_000
    assert data["next_due"]["date"] == detail["next_due"]["date"] and data["label"] == "Tracteur"
    assert finance.loans(CTX, books["fy"], {"loan_id": 999}) is None


# ------------------------------------------------------------------ aides et marges (services de leurs écrans)

def test_pac_aids_use_the_aids_screen_totals(books, monkeypatch):
    from app.services import aids
    assert finance.pac_aids(CTX, books["fy"], {"campaign": 2026}) is None
    monkeypatch.setattr(aids, "listing", lambda campaign: ["a", "b"] if campaign == 2025 else [])
    monkeypatch.setattr(aids, "totals", lambda rows: {"requested_cents": 0, "acquired_cents": 900, "paid_cents": 400,
                                                       "remaining_cents": 500})
    monkeypatch.setattr(aids, "default_campaign", lambda: 2025)
    assert finance.pac_aids(CTX, books["fy"], {}) == {"campaign": 2025, "count": 2, "acquired_cents": 900,
                                                      "paid_cents": 400, "remaining_cents": 500}


def test_chart_margins_use_the_margins_screen(books, monkeypatch):
    from app.services import analytic_margins
    rows = [{"activity_id": 1, "activity": "Blé", "campaign_year": 2026, "production_cents": 100000,
             "gross_margin_cents": 40000, "result_after_cents": 15000},
            {"activity_id": 2, "activity": "Maïs", "campaign_year": 2026, "production_cents": 50000,
             "gross_margin_cents": 10000, "result_after_cents": -2000}]
    calls = []
    monkeypatch.setattr(analytic_margins, "view", lambda fy, campaign: calls.append(campaign) or {"productions": rows})
    data = finance.chart_margins(CTX, books["fy"], {"activity_id": 2, "campaign": 2026})
    assert calls == [2026] and data["rows"] == [{"label": "Maïs 2026", "produit": 500.0, "marge": 100.0, "resultat": -20.0}]
    assert len(finance.chart_margins(CTX, books["fy"], {})["rows"]) == 2
    assert finance.chart_margins(CTX, books["fy"], {"activity_id": 9}) is None


# ------------------------------------------------------------------ 12 mois glissants

def test_rolling12_period():
    assert q.rolling12(date(2026, 12, 12)) == q.Period(date(2026, 1, 1), date(2026, 12, 12))
    assert q.rolling12(date(2026, 3, 31)) == q.Period(date(2025, 4, 1), date(2026, 3, 31))


def test_rolling12_result_spans_fiscal_years_without_opening_entries(books):
    old = FiscalYear(label="2025", start_date=date(2025, 1, 1), end_date=date(2025, 12, 31))
    db.session.add(old)
    db.session.commit()
    _entry(books, date(2026, 2, 1), [("512000", 12000, 0), ("706000", 0, 12000)])
    _entry({**books, "fy": old}, date(2025, 11, 5), [("512000", 3000, 0), ("706000", 0, 3000)])
    _entry(books, date(2026, 1, 1), [("512000", 9999, 0), ("706000", 0, 9999)], source="OPENING")
    labels, produits, _c, _n = q.monthly_result(q.rolling12(date(2026, 3, 15)))
    assert labels[0] == "04/2025" and len(labels) == 12
    assert dict(zip(labels, produits))["11/2025"] == 30 and dict(zip(labels, produits))["02/2026"] == 120
    assert dict(zip(labels, produits))["01/2026"] == 0                              # à-nouveaux exclus
    # Exercice : comportement d'origine.
    assert sum(q.monthly_result(books["fy"])[1]) == 120 + 99.99


def test_period_setting_switches_the_chart(books, monkeypatch):
    seen = []
    monkeypatch.setattr(q, "monthly_result", lambda period: seen.append(period) or ([], [], [], []))
    charts.chart_result(CTX, books["fy"], {"period": "rolling12"})
    charts.chart_result(CTX, books["fy"], {})
    assert isinstance(seen[0], q.Period) and seen[1] is books["fy"]


# ------------------------------------------------------------------ catalogue

def test_tb3_availability():
    keys = lambda ctx: {t.key for t in catalog.available_types(ctx)}   # noqa: E731
    farm = keys(CTX)
    assert {"bank_balance", "vat_due", "stock", "pac_aids", "loans", "chart_margins"} <= farm
    bare = keys(Context(chart="agri", bookkeeping="double", role="admin"))
    assert not {"bank_balance", "loans", "chart_margins"} & bare                  # ni compte, ni emprunt, ni activité
    simple = keys(Context(chart="agri", bookkeeping="simple", role="admin", has_bank_accounts=True))
    assert "vat_due" not in simple and "stock" not in simple and "bank_balance" in simple
    asso = keys(Context(chart="asso", bookkeeping="double", role="admin", has_activities=True))
    assert not {"stock", "pac_aids", "chart_margins"} & asso
    assert not keys(Context(chart="agri", bookkeeping="double", role="delivery", has_bank_accounts=True)) & farm
    assert all(catalog.get(k).since == "2026.12.5" for k in ("bank_balance", "vat_due", "loans"))
    assert catalog.get("todo").since is None


def test_period_setting_is_validated():
    kind = catalog.get("chart_result")
    assert layout.settings_problem(kind, {"period": "rolling12"}) is None
    assert layout.settings_problem(kind, {"period": "forever"})


def test_cell_api_passes_the_settings(books, login_as):
    client = login_as(role="treasurer")
    url = f"/api/v1/dashboard/cells/bank_balance?fy_id={books['fy'].id}"
    assert client.get(url).get_json()["data"]["bank_cents"] == 47500
    assert client.get(f"{url}&bank_account_id={books['cic'].id}").get_json()["data"]["bank_cents"] == 7500
    assert client.get(f"{url}&bank_account_id=999").get_json()["data"] is None
    assert client.get(f"{url}&nope=1").get_json()["data"]["bank_cents"] == 47500  # réglage inconnu ignoré
