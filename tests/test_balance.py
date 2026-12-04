"""Balance (lot A, claudedocs/design_editions_balance.md) : ordre du plan, sous-totaux, total et contrôle,
API compatible."""
from datetime import date

import pytest

from app.extensions import db
from app.models import Account, FiscalYear, Journal, JournalEntry, JournalLine
from app.services import balance

LEAVES = ("401001", "40109", "4011", "411000", "606", "703")


@pytest.fixture()
def ledger(app):
    fy = FiscalYear(label="2025", start_date=date(2025, 1, 1), end_date=date(2025, 12, 31))
    journal = Journal(code="OD", label="Opérations diverses")
    headers = [Account(code="4", label="COMPTES DE TIERS", account_type="LIABILITY", is_header=True),
               Account(code="401", label="Fournisseurs", account_type="LIABILITY", is_header=True)]
    accounts = {code: Account(code=code, label=f"Compte {code}", account_type="ASSET") for code in LEAVES}
    db.session.add_all([fy, journal, *headers, *accounts.values()])
    db.session.flush()

    def entry(lines):
        e = JournalEntry(fiscal_year_id=fy.id, journal_id=journal.id, entry_date=date(2025, 3, 1),
                         description="Test", is_balanced=True)
        db.session.add(e)
        db.session.flush()
        for code, debit, credit in lines:
            db.session.add(JournalLine(entry_id=e.id, account_id=accounts[code].id, debit_cents=debit,
                                       credit_cents=credit))
        db.session.flush()

    entry([("606", 1000, 0), ("401001", 0, 1000)])
    entry([("606", 500, 0), ("40109", 0, 500)])
    entry([("4011", 200, 0), ("703", 0, 200)])
    entry([("411000", 3000, 0), ("703", 0, 3000)])
    db.session.commit()
    return {"fy": fy, "accounts": accounts, "entry": entry}


def _codes(result):
    return [line.code if line.kind == "account" else line.key for line in result.lines]


def test_accounts_follow_the_chart_order(ledger):
    result = balance.build(ledger["fy"].id)
    assert _codes(result) == ["401001", "40109", "4011", "411000", "606", "703", "total"]
    assert [a.code for a in result.accounts] == ["401001", "40109", "4011", "411000", "606", "703"]


def test_group_and_class_subtotals(ledger):
    result = balance.build(ledger["fy"].id, subtotals=frozenset({"class", "group"}))
    assert _codes(result) == ["401001", "40109", "4011", "g:401", "411000", "c:4", "606", "c:6", "703", "c:7",
                              "total"]
    lines = {line.key: line for line in result.lines}
    assert lines["g:401"].label == "Total 401 — Fournisseurs"
    assert lines["c:4"].label == "Total classe 4 — Comptes de tiers"   # majuscules du plan → phrase
    assert lines["c:6"].label == "Total classe 6"                       # pas d'en-tête : code seul
    assert lines["g:401"].sums == balance.Sums(200, 1500, 200, 1500)    # soldes additionnés sans compensation
    assert lines["c:4"].sums == balance.Sums(3200, 1500, 3200, 1500)
    assert "g:411" not in lines                                         # un seul compte : pas de sous-total (D1)
    assert result.subtotals_applied == ("class", "group")


def test_descending_keeps_each_subtotal_under_its_group(ledger):
    result = balance.build(ledger["fy"].id, descending=True, subtotals=frozenset({"class", "group"}))
    assert _codes(result) == ["703", "c:7", "606", "c:6", "411000", "4011", "40109", "401001", "g:401", "c:4",
                              "total"]


def test_amount_sort_ignores_subtotals(ledger):
    result = balance.build(ledger["fy"].id, "credit_cents", True, frozenset({"class", "group"}))
    assert _codes(result) == ["703", "401001", "40109", "4011", "411000", "606", "total"]
    assert result.subtotals_applied == ()


def test_total_and_control(ledger):
    result = balance.build(ledger["fy"].id)
    assert result.total == balance.Sums(4700, 4700, 4700, 4700) and result.balanced
    ledger["entry"]([("606", 1200, 0)])   # écriture déséquilibrée fabriquée
    result = balance.build(ledger["fy"].id)
    assert not result.balanced and result.gaps == {"movements": 1200, "balances": 1200}
    assert result.lines[-1].kind == "total" and result.lines[-1].sums.debit_cents == 5900


def test_parse_sort_and_subtotals():
    assert balance.parse_sort(None) == ("code", False)
    assert balance.parse_sort("-debit_cents") == ("debit_cents", True)
    with pytest.raises(balance.BalanceError):
        balance.parse_sort("drop")
    assert balance.parse_subtotals("class, group,foo") == frozenset({"class", "group"})


def test_api_keeps_items_and_adds_lines(login_as, ledger):
    client = login_as()
    fy_id = ledger["fy"].id
    body = client.get(f"/api/v1/reports/balance?fy_id={fy_id}&subtotals=class,group").get_json()
    assert [i["code"] for i in body["items"]] == list(LEAVES)
    assert set(body["items"][0]) == {"account_id", "code", "label", "debit_cents", "credit_cents",
                                     "balance_debit_cents", "balance_credit_cents"}
    assert body["lines"][3]["kind"] == "group" and body["lines"][-1]["kind"] == "total"
    assert body["totals"]["balanced"] is True and body["totals"]["debit_cents"] == 4700
    assert body["meta"]["sort"] == "code" and body["meta"]["subtotals_applied"] == ["class", "group"]

    body = client.get(f"/api/v1/reports/balance?fy_id={fy_id}&sort=-label&subtotals=class").get_json()
    assert body["meta"]["subtotals_applied"] == [] and body["meta"]["sort"] == "-label"
    assert client.get(f"/api/v1/reports/balance?fy_id={fy_id}&sort=drop").status_code == 422
