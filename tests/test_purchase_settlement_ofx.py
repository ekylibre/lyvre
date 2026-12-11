"""Règlement des factures saisies depuis un compte hors Qonto (OFX) : candidats, lien auto, choix."""
import io
from datetime import date

import pytest

from app.extensions import db
from app.models import (
    Account, BankAccount, BankTransaction, Entity, FiscalYear, Journal, Purchase, PurchaseLine,
    PurchasePayment, Rule,
)
from app.services import purchase_posting, purchase_settlement as ps
from app.services.ledger import LedgerError, post_entry
from app.services.reconciler import reconcile


@pytest.fixture()
def books(app):
    accounts = {code: Account(code=code, label=f"Compte {code}", account_type="EXPENSE")
                for code in ("401", "512", "5121", "6061")}
    fy = FiscalYear(label="2026", start_date=date(2026, 1, 1), end_date=date(2026, 12, 31))
    db.session.add_all([*accounts.values(), fy, Journal(code="AC", label="Achats"),
                        Journal(code="BQ", label="Banque")])
    db.session.flush()
    bank = BankAccount(label="Crédit Coopératif", account_id=accounts["512"].id)
    qonto = BankAccount(label="Qonto", account_id=accounts["5121"].id, qonto_account_id="qa-1")
    db.session.add_all([bank, qonto])
    db.session.commit()
    return {"fy": fy, "bank": bank, "qonto": qonto, **accounts}


def txn(books, day, amount=-3999, fitid=None, bank=None, **extra):
    t = BankTransaction(bank_account_id=(bank or books["bank"]).id,
                        fitid=fitid or f"OFX-{BankTransaction.query.count() + 1}",
                        transaction_date=day, amount_cents=amount, label="PRLV FREE", **extra)
    db.session.add(t)
    db.session.commit()
    return t


def invoice(books, number="F-1", total=3999, day=date(2026, 9, 2), due=date(2026, 9, 4),
            supplier="Free", post=True, **extra):
    entity = Entity.query.filter_by(name=supplier).first() or Entity(name=supplier)
    p = Purchase(source="manual", invoice_number=number, issue_date=day, due_date=due,
                 total_cents=total, entity=entity, lines_edited=True, **extra)
    p.lines = [PurchaseLine(position=0, account=books["6061"], untaxed_cents=total, vat_rate_bp=0,
                            vat_cents=0, total_cents=total)]
    db.session.add(p)
    db.session.commit()
    if post:
        purchase_posting.post(p)
        db.session.commit()
    return p


def lines(entry):
    return sorted((l.account.code, l.debit_cents, l.credit_cents) for l in entry.lines)


# ------------------------------------------------------------------ candidats

def test_candidates_window_amount_and_bank(books):
    p = invoice(books, post=False)
    good = txn(books, date(2026, 9, 4))
    txn(books, date(2026, 8, 27))                       # avant date − 5 j
    txn(books, date(2026, 11, 4))                       # après échéance + 60 j
    txn(books, date(2026, 9, 5), amount=-4000)          # autre montant
    claimed = txn(books, date(2026, 9, 5), bank=books["qonto"], fitid="qt-claimed")  # réclamée par Qonto
    other = invoice(books, number="Q-9", post=False)
    other.source, other.qonto_id = "qonto", "si-9"
    other.payments.append(PurchasePayment(qonto_transaction_id=claimed.fitid, origin="qonto"))
    db.session.commit()
    txn(books, date(2026, 9, 6), is_reversed=True)      # annulée
    late = txn(books, date(2026, 11, 3))                # dernier jour de la fenêtre
    assert ps.match_window(p) == (date(2026, 8, 28), date(2026, 11, 3))
    assert ps.match_candidates(p) == [good, late]


def test_entered_invoice_paid_by_a_free_qonto_transaction(books):
    """Facture saisie (abonnement Qonto, absente du module Factures fournisseurs) payée par le compte Qonto :
    la transaction Qonto que Qonto ne rattache à aucune facture la règle ; la synchro le fait seule."""
    p = invoice(books)
    paid = txn(books, date(2026, 9, 2), bank=books["qonto"], fitid="qt-free")
    assert ps.match_candidates(p) == [paid]
    assert ps.auto_match()["matched"] == 1
    assert p.payments[0].bank_transaction == paid and p.payments[0].journal_entry_id is not None
    # Si Qonto désigne ensuite cette transaction pour la facture (facture envoyée à Qonto) : pas de second lien.
    p.raw_payload = '{"matched_transactions": [{"transaction_id": "qt-free"}]}'
    ps.link_invoice(p)
    assert len(p.payments) == 1


def test_candidates_prefer_same_supplier_then_nearest_date(books):
    p = invoice(books, post=False)
    near = txn(books, date(2026, 9, 5))
    same = txn(books, date(2026, 10, 20), entity_id=p.entity_id)
    assert ps.match_candidates(p) == [same, near]


def test_credit_note_matches_a_credit(books):
    p = invoice(books, is_credit_note=True, post=False)
    txn(books, date(2026, 9, 5))
    refund = txn(books, date(2026, 9, 6), amount=3999)
    assert ps.match_candidates(p) == [refund]


# ------------------------------------------------------------------ lien automatique

def test_posting_links_and_settles_unique_debit(books):
    t = txn(books, date(2026, 9, 4))
    p = invoice(books, post=False)
    outcome = purchase_posting.post_ready([p])
    assert outcome["posted"] == 1 and outcome["settled"] == 1
    (payment,) = p.payments
    assert payment.origin == "match" and payment.qonto_transaction_id is None
    assert lines(payment.journal_entry) == [("401001", 3999, 0), ("512", 0, 3999)]
    assert t.reconciled and t.journal_line.entry == payment.journal_entry and t.entity_id == p.entity_id
    assert payment.journal_entry.source == "OFX_IMPORT"


def test_ambiguous_debits_are_not_linked(books):
    txn(books, date(2026, 9, 4))
    txn(books, date(2026, 9, 10))
    p = invoice(books)
    assert ps.auto_match() == {"matched": 0, "settled": 0, "errors": []}
    assert p.payments == [] and len(ps.match_candidates(p)) == 2


def test_debit_shared_by_two_invoices_is_not_linked(books):
    a = invoice(books, number="F-1")
    b = invoice(books, number="F-2", supplier="Orange")
    txn(books, date(2026, 9, 4))
    assert ps.auto_match()["matched"] == 0 and not a.payments and not b.payments


def test_import_later_links_pending_invoice(books):
    p = invoice(books)
    assert ps.auto_match()["matched"] == 0
    txn(books, date(2026, 9, 5))
    assert ps.auto_match() == {"matched": 1, "settled": 1, "errors": []}
    assert p.payments[0].journal_entry is not None
    assert ps.auto_match()["matched"] == 0  # déjà réglée


def test_qonto_invoices_and_unposted_ignored(books):
    qonto = invoice(books, number="Q-1", post=False)
    qonto.source, qonto.qonto_id = "qonto", "si-1"
    purchase_posting.post(qonto)
    invoice(books, number="F-2", supplier="Orange", post=False)
    db.session.commit()
    txn(books, date(2026, 9, 4))
    assert ps.auto_match()["matched"] == 0


def test_old_rule_entry_replaced_on_link(books):
    """Écriture de règle d'avant (banque / 6… directement) : remplacée elle aussi au lien automatique."""
    t = txn(books, date(2026, 9, 4))
    entry = post_entry(fiscal_year_id=books["fy"].id, journal_id=Journal.query.filter_by(code="BQ").one().id,
                       entry_date=t.transaction_date, description="Règle Free",
                       lines=[{"account_id": books["6061"].id, "label": "Free", "debit_cents": 3999, "credit_cents": 0},
                              {"account_id": books["512"].id, "label": "Free", "debit_cents": 0, "credit_cents": 3999}],
                       source="OFX_IMPORT", source_ref=f"FITID:{t.fitid}", commit=False)
    reconcile(t.id, next(l.id for l in entry.lines if l.account_id == books["512"].id), commit=False)
    db.session.commit()
    p = invoice(books)
    assert ps.auto_match() == {"matched": 1, "settled": 1, "errors": []}
    assert db.session.get(type(entry), entry.id) is None and ps.to_replace() == []
    assert lines(p.payments[0].journal_entry)[1] == ("512", 0, 3999)


def test_manually_reconciled_debit_not_offered(books):
    t = txn(books, date(2026, 9, 4))
    entry = post_entry(fiscal_year_id=books["fy"].id, journal_id=Journal.query.filter_by(code="BQ").one().id,
                       entry_date=t.transaction_date, description="Saisie",
                       lines=[{"account_id": books["6061"].id, "label": "x", "debit_cents": 3999, "credit_cents": 0},
                              {"account_id": books["512"].id, "label": "x", "debit_cents": 0, "credit_cents": 3999}],
                       commit=False)
    reconcile(t.id, next(l.id for l in entry.lines if l.account_id == books["512"].id), commit=False)
    db.session.commit()
    assert ps.match_candidates(invoice(books)) == []


# ------------------------------------------------------------------ choix, annulation

def test_link_manual_then_unlink(books):
    first = txn(books, date(2026, 9, 4))
    second = txn(books, date(2026, 9, 10))
    p = invoice(books)
    assert ps.link_manual(p, second.id)["settled"] == 1
    payment = p.payments[0]
    assert payment.origin == "manual" and second.reconciled and not first.reconciled
    with pytest.raises(LedgerError, match="n'attend pas"):
        ps.link_manual(p, first.id)

    ps.unlink(payment)
    db.session.refresh(second)
    assert p.payments == [] and not second.reconciled and second.journal_line_id is None
    assert PurchasePayment.query.count() == 0
    # Le règlement a rattaché le fournisseur à la transaction : elle reste proposée en premier.
    assert ps.match_candidates(p) == [second, first]


def test_link_manual_refuses_foreign_transaction(books):
    too_big = txn(books, date(2026, 9, 4), amount=-4000)
    refund = txn(books, date(2026, 9, 4), amount=3999)
    too_early = txn(books, date(2026, 8, 20), amount=-100)
    p = invoice(books)
    for other in (too_big, refund, too_early):
        with pytest.raises(LedgerError, match="ne peut pas"):
            ps.link_manual(p, other.id)


# ------------------------------------------------------------------ règlement en plusieurs fois

def test_invoice_paid_by_several_transactions(books):
    """Facture de 1 000 € payée en trois fois : un règlement par ligne, lettrage complet au dernier."""
    p = invoice(books, total=100000)
    first = txn(books, date(2026, 9, 5), amount=-30000)
    second = txn(books, date(2026, 10, 5), amount=-30000)
    third = txn(books, date(2026, 12, 20), amount=-40000)   # hors fenêtre de suggestion : choix manuel
    assert ps.match_candidates(p) == [first, second]
    assert ps.auto_match()["matched"] == 0                       # aucun montant égal au restant
    assert ps.link_manual(p, [first.id, second.id])["settled"] == 2
    assert ps.paid_cents(p) == 60000 and ps.remaining_cents(p) == 40000 and ps.awaiting_payment(p)
    assert first.reconciled and second.reconciled
    entries = {pay.journal_entry_id for pay in p.payments}
    assert len(entries) == 2
    assert all(lines(pay.journal_entry) == [("401001", 30000, 0), ("512", 0, 30000)] for pay in p.payments)

    with pytest.raises(LedgerError, match="dépasse"):
        ps.link_manual(p, [third.id, txn(books, date(2026, 12, 21), amount=-100).id])
    assert ps.open_for_transaction(third) == [p]
    assert ps.link_manual(p, third.id)["settled"] == 1
    assert ps.remaining_cents(p) == 0 and not ps.awaiting_payment(p)
    assert ps.open_for_transaction(txn(books, date(2026, 12, 22), amount=-100)) == []
    supplier_lines = [l for e in [p.journal_entry, *(pay.journal_entry for pay in p.payments)]
                      for l in e.lines if l.account.code.startswith("401")]
    assert all(l.lettering_id is not None for l in supplier_lines)
    assert len({l.lettering_id for l in supplier_lines}) == 1
    assert not supplier_lines[0].lettering.partial


def test_remaining_reaches_auto_match(books):
    """Après un premier règlement partiel, la ligne de montant égal au restant se lie seule."""
    p = invoice(books, total=10000)
    part = txn(books, date(2026, 9, 5), amount=-4000)
    ps.link_manual(p, [part.id])
    rest = txn(books, date(2026, 9, 20), amount=-6000)
    assert ps.exact_candidates(p) == [rest]
    assert ps.auto_match()["matched"] == 1 and ps.remaining_cents(p) == 0


def test_credit_note_refunded_in_two_credits(books):
    p = invoice(books, total=5000, is_credit_note=True)
    a = txn(books, date(2026, 9, 5), amount=2000)
    b = txn(books, date(2026, 9, 6), amount=3000)
    txn(books, date(2026, 9, 6), amount=-2000)                  # débit : jamais pour un avoir
    assert set(ps.match_candidates(p)) == {a, b}
    assert ps.open_for_transaction(a) == [p]
    assert ps.link_manual(p, [a.id, b.id])["settled"] == 2 and ps.remaining_cents(p) == 0


def test_qonto_payment_cannot_be_unlinked(books):
    p = invoice(books)
    payment = PurchasePayment(purchase=p, qonto_transaction_id="tx-1")
    db.session.add(payment)
    db.session.commit()
    with pytest.raises(LedgerError, match="Qonto"):
        ps.unlink(payment)


# ------------------------------------------------------------------ écrans

OFX = """OFXHEADER:100
DATA:OFXSGML
VERSION:102
SECURITY:NONE
ENCODING:USASCII
CHARSET:1252
COMPRESSION:NONE
OLDFILEUID:NONE
NEWFILEUID:NONE

<OFX><SIGNONMSGSRSV1><SONRS><STATUS><CODE>0<SEVERITY>INFO</STATUS><DTSERVER>20260930<LANGUAGE>FRA</SONRS></SIGNONMSGSRSV1>
<BANKMSGSRSV1><STMTTRNRS><TRNUID>1<STATUS><CODE>0<SEVERITY>INFO</STATUS>
<STMTRS><CURDEF>EUR<BANKACCTFROM><BANKID>42559<ACCTID>0001<ACCTTYPE>CHECKING</BANKACCTFROM>
<BANKTRANLIST><DTSTART>20260901<DTEND>20260930
<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20260904<TRNAMT>-39.99<FITID>FREE0904<NAME>PRLV SEPA FREE</STMTTRN>
</BANKTRANLIST><LEDGERBAL><BALAMT>100.00<DTASOF>20260930</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>
"""


def test_ofx_import_settles_pending_invoice(books, login_as):
    p = invoice(books)
    client = login_as()
    body = client.post("/api/v1/imports/ofx", data={"bank_account_id": str(books["bank"].id),
                                                     "ofx_file": (io.BytesIO(OFX.encode()), "releve.ofx")},
                       content_type="multipart/form-data").get_json()
    messages = [n["message"] for n in body["notices"]]
    assert "1 transaction(s) importée(s), 0 doublon(s) ignoré(s)." in messages
    assert "1 facture(s) d'achat rattachée(s) à leur paiement, 1 règlement(s) passé(s)." in messages
    assert body["result"]["settled"] == 1
    db.session.expire_all()
    assert Purchase.query.get(p.id).payments[0].journal_entry is not None


def _import(client, books, bank=None):
    return client.post("/api/v1/imports/ofx", data={"bank_account_id": str((bank or books["bank"]).id),
                                                     "ofx_file": (io.BytesIO(OFX.encode()), "releve.ofx")},
                       content_type="multipart/form-data")


def test_ofx_import_applies_rules(books, login_as):
    """Comme après une synchro Qonto, les règles s'appliquent aux transactions importées."""
    db.session.add(Rule(position=1, name="Free", label_contains="FREE", account_code="6061",
                        category="Télécom", is_active=True))
    db.session.commit()
    body = _import(login_as(), books).get_json()
    assert body["result"]["rules_matched"] == 1 and body["result"]["rules_posted"] == 1
    assert "1 transaction(s) catégorisée(s) par les règles, 1 écriture(s) passée(s) et rapprochée(s)." in \
        [n["message"] for n in body["notices"]]
    bt = BankTransaction.query.filter_by(fitid="FREE0904").one()
    assert bt.category == "Télécom" and bt.reconciled is True


def test_ofx_import_rules_leave_invoice_payment_alone(books, login_as):
    """La transaction qui paie une facture saisie est réglée par la facture, pas par la règle."""
    invoice(books)
    db.session.add(Rule(position=1, name="Free", label_contains="FREE", account_code="6061", is_active=True))
    db.session.commit()
    body = _import(login_as(), books).get_json()
    assert body["result"]["settled"] == 1 and body["result"]["rules_posted"] == 0


def test_ofx_import_refuses_cash_account(books, login_as):
    cash = BankAccount(label="Caisse", account_id=books["6061"].id, kind="cash")
    db.session.add(cash)
    db.session.commit()
    resp = _import(login_as(), books, bank=cash)
    assert resp.status_code == 422
    assert "Banque › Comptes et caisses" in resp.get_json()["error"]["message"]


def _api(path=""):
    return f"/api/v1/purchases{path}"


def _numbers(client, qs):
    return [r["invoice_number"] for r in client.get(_api(f"?{qs}")).get_json()["items"]]


def _notices(resp):
    return " ".join(n["message"] for n in resp.get_json().get("notices", [])) or resp.get_json()["error"]["message"]


def test_detail_suggestions_link_and_undo(books, login_as):
    first = txn(books, date(2026, 9, 4))
    txn(books, date(2026, 9, 10))
    p = invoice(books)
    client = login_as()
    assert len(client.get(_api(f"/{p.id}")).get_json()["suggestions"]) == 2
    client.post(_api(f"/{p.id}/payments"), json={"bank_transaction_id": first.id})
    db.session.expire_all()
    p = db.session.get(Purchase, p.id)
    assert p.payments[0].origin == "manual" and p.payments[0].journal_entry is not None
    body = client.get(_api(f"/{p.id}")).get_json()
    assert [x["status_label"] for x in body["payments"]] == ["Réglée"] and body["suggestions"] == []
    assert "F-1" not in _numbers(client, "unpaid=1")

    client.delete(_api(f"/{p.id}/payments/{p.payments[0].id}"))
    db.session.expire_all()
    assert db.session.get(Purchase, p.id).payments == []
    assert "F-1" in _numbers(client, "unpaid=1")


def test_detail_without_candidate(books, login_as):
    p = invoice(books)
    body = login_as().get(_api(f"/{p.id}")).get_json()
    assert body["suggestions"] == [] and body["awaiting_payment"] and body["match_window"][0] == "2026-08-28"


def test_payment_routes_errors_and_rule_warning(books, login_as):
    t = txn(books, date(2026, 9, 4))
    other = txn(books, date(2026, 9, 5), amount=-4000)
    entry = post_entry(fiscal_year_id=books["fy"].id, journal_id=Journal.query.filter_by(code="BQ").one().id,
                       entry_date=t.transaction_date, description="Règle",
                       lines=[{"account_id": books["6061"].id, "label": "x", "debit_cents": 3999, "credit_cents": 0},
                              {"account_id": books["512"].id, "label": "x", "debit_cents": 0, "credit_cents": 3999}],
                       source="OFX_IMPORT", source_ref=f"FITID:{t.fitid}", commit=False)
    reconcile(t.id, next(l.id for l in entry.lines if l.account_id == books["512"].id), commit=False)
    db.session.commit()
    txn(books, date(2026, 9, 6))  # second candidat : pas de lien automatique
    p = invoice(books)
    client = login_as()
    assert any(s["rule"] for s in client.get(_api(f"/{p.id}")).get_json()["suggestions"])
    resp = client.post(_api(f"/{p.id}/payments"), json={"bank_transaction_id": other.id})
    assert resp.status_code == 422 and "ne peut pas régler la facture" in _notices(resp)
    assert "écritures de règle remplacées" in _notices(client.post(_api(f"/{p.id}/payments"),
                                                                   json={"bank_transaction_id": t.id}))
    qonto_payment = PurchasePayment(purchase=invoice(books, number="F-2", supplier="Orange"),
                                    qonto_transaction_id="tx-1")
    db.session.add(qonto_payment)
    db.session.commit()
    page = _notices(client.delete(_api(f"/{qonto_payment.purchase_id}/payments/{qonto_payment.id}")))
    assert "ne se défait pas ici" in page


def test_routes_link_several_lines_from_invoice_and_from_transaction(books, login_as):
    p = invoice(books, total=10000)
    a = txn(books, date(2026, 9, 5), amount=-3000)
    b = txn(books, date(2026, 9, 6), amount=-3000)
    c = txn(books, date(2026, 12, 6), amount=-4000)
    client = login_as()
    detail = client.get(_api(f"/{p.id}")).get_json()
    assert detail["remaining_cents"] == 10000 and [s["id"] for s in detail["suggestions"]] == [a.id, b.id]
    resp = client.post(_api(f"/{p.id}/payments"), json={"bank_transaction_ids": [a.id, b.id]})
    assert resp.status_code == 200 and "2 règlements passés et rapprochés." in _notices(resp)
    assert "Restant à régler : 40,00 €" in _notices(resp)
    found = client.get(f"/api/v1/bank-transactions/{c.id}/open-invoices").get_json()
    assert found["kind"] == "purchase" and found["items"][0]["id"] == p.id
    assert found["items"][0]["remaining_cents"] == 4000
    assert client.post(_api(f"/{p.id}/payments"), json={"bank_transaction_ids": [c.id]}).status_code == 200
    detail = client.get(_api(f"/{p.id}")).get_json()
    assert detail["remaining_cents"] == 0 and not detail["awaiting_payment"] and len(detail["payments"]) == 3
