"""Issue #3 : pièces justificatives jointes aux écritures (claudedocs/besoins_microba_partie_double_pieces.md § PJ)."""
import io
import zipfile
from datetime import date

import pytest

from app.extensions import db
from app.models import Account, EntryAttachment, FiscalYear, Journal, JournalEntry, JournalLine
from app.services import entry_attachments, validation

PDF = b"%PDF-1.4 facture EDF\n%%EOF"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def _entry(fy, journal, ref, source="MANUAL"):
    bank = Account.query.filter_by(code="512").first() or Account(code="512", label="Banque")
    expense = Account.query.filter_by(code="606").first() or Account(code="606", label="Achats")
    db.session.add_all([bank, expense])
    db.session.flush()
    entry = JournalEntry(fiscal_year_id=fy.id, journal_id=journal.id, entry_date=date(2025, 3, 15), reference=ref,
                         description="Facture EDF", is_balanced=True, source=source)
    entry.lines = [JournalLine(account_id=expense.id, debit_cents=8450, credit_cents=0),
                   JournalLine(account_id=bank.id, debit_cents=0, credit_cents=8450)]
    db.session.add(entry)
    db.session.commit()
    return entry


@pytest.fixture(autouse=True)
def _uploads(app, tmp_path, monkeypatch):
    """Pièces écrites dans un dossier temporaire, pas dans instance/ du dépôt."""
    monkeypatch.setattr(app, "instance_path", str(tmp_path))


@pytest.fixture()
def closed(app, login_as):
    """Écriture validée d'un exercice clôturé définitivement, FEC figé."""
    client = login_as()
    fy = FiscalYear(label="2025", start_date=date(2025, 1, 1), end_date=date(2025, 12, 31))
    journal = Journal(code="BQ", label="Banque")
    db.session.add_all([fy, journal, Journal(code="AN", label="À-nouveaux")])
    db.session.commit()
    entry = _entry(fy, journal, "F123")
    validation.validate(fy, [entry], "manual")
    fy.closed, fy.status, fy.fec_sha256 = True, "closed", "a" * 64
    db.session.commit()
    return {"client": client, "fy": fy, "journal": journal, "entry": entry}


def _upload(client, entry_id, *files):
    data = {"files": [(io.BytesIO(body), name) for body, name in files]}
    return client.post(f"/api/v1/entries/{entry_id}/attachments", data=data, content_type="multipart/form-data")


def test_attach_to_validated_entry_of_closed_year(closed):
    entry, client = closed["entry"], closed["client"]
    before = [(l.account_id, l.debit_cents, l.credit_cents) for l in entry.lines]
    number = entry.validation_number
    resp = _upload(client, entry.id, (PDF, "F123.pdf"), (PNG, "F123-photo.png"))
    assert resp.status_code == 201, resp.get_json()
    body = resp.get_json()
    assert [i["name"] for i in body["items"]] == ["F123.pdf", "F123-photo.png"]
    assert body["items"][0]["created_by"] == "user@example.org" and len(body["items"][0]["sha256"]) == 64
    db.session.expire_all()
    entry = db.session.get(JournalEntry, entry.id)
    assert [(l.account_id, l.debit_cents, l.credit_cents) for l in entry.lines] == before
    assert entry.validation_number == number and closed["fy"].fec_sha256 == "a" * 64
    file = client.get(body["items"][0]["url"])
    assert file.status_code == 200 and file.data == PDF


def test_duplicate_and_bad_type_refused(closed):
    client, entry = closed["client"], closed["entry"]
    assert _upload(client, entry.id, (PDF, "F123.pdf")).status_code == 201
    again = _upload(client, entry.id, (PDF, "copie.pdf"))
    assert again.status_code == 422 and "déjà jointe" in again.get_json()["error"]["message"]
    bad = _upload(client, entry.id, (b"hello", "note.txt"))
    assert bad.status_code == 422 and "non accepté" in bad.get_json()["error"]["message"]


def test_remove_is_traced_and_file_kept(closed, login_as):
    client, entry = closed["client"], closed["entry"]
    item = _upload(client, entry.id, (PDF, "F123.pdf")).get_json()["items"][0]
    no_reason = client.post(f"/api/v1/entries/{entry.id}/attachments/{item['id']}/remove", json={})
    assert no_reason.status_code == 422 and "reason" in no_reason.get_json()["error"]["fields"]
    resp = client.post(f"/api/v1/entries/{entry.id}/attachments/{item['id']}/remove", json={"reason": "Mauvaise facture"})
    assert resp.status_code == 200 and resp.get_json()["items"] == []
    row = db.session.get(EntryAttachment, item["id"])
    assert row.removed_reason == "Mauvaise facture" and entry_attachments.file_path(row) is not None
    assert client.get(item["url"]).status_code == 404               # retirée : invisible hors administrateur
    admin = login_as(is_admin=True)
    history = admin.get(f"/api/v1/entries/{entry.id}/attachments?removed=1").get_json()["items"]
    assert history[0]["removed"] and history[0]["removed_by"] == "user@example.org"
    assert admin.get(item["url"]).status_code == 200


def test_accountant_reads_but_cannot_attach(closed):
    from app.models import InstanceMembership
    item = _upload(closed["client"], closed["entry"].id, (PDF, "F123.pdf")).get_json()["items"][0]
    InstanceMembership.query.update({"role": "accountant"})   # même utilisateur, devenu expert-comptable
    db.session.commit()
    accountant = closed["client"]
    assert _upload(accountant, closed["entry"].id, (PNG, "x.png")).status_code == 403
    assert accountant.get(item["url"]).status_code == 200


def test_missing_filter_and_counts(closed):
    client, fy, journal = closed["client"], closed["fy"], closed["journal"]
    _entry(fy, journal, "F124")
    _entry(fy, journal, "F125", source="OPENING")   # à-nouveaux : sans objet
    _upload(client, closed["entry"].id, (PDF, "F123.pdf"))
    body = client.get(f"/api/v1/entries?fy_id={fy.id}&pieces=missing").get_json()
    assert [i["reference"] for i in body["items"]] == ["F124"]
    listed = {i["reference"]: i["attachments"] for i in client.get(f"/api/v1/entries?fy_id={fy.id}").get_json()["items"]}
    assert listed["F123"] == 1 and listed["F124"] == 0


def test_deleting_a_draft_keeps_its_pieces(app, login_as):
    client = login_as()
    fy = FiscalYear(label="2025", start_date=date(2025, 1, 1), end_date=date(2025, 12, 31))
    journal = Journal(code="BQ", label="Banque")
    db.session.add_all([fy, journal])
    db.session.commit()
    entry = _entry(fy, journal, "F200")
    item = _upload(client, entry.id, (PDF, "F200.pdf")).get_json()["items"][0]
    assert client.delete(f"/api/v1/entries/{entry.id}").status_code == 200
    row = db.session.get(EntryAttachment, item["id"])
    assert row.entry_id is None and row.entry_reference == "F200" and entry_attachments.file_path(row) is not None


def test_documents_and_accountant_archive(closed):
    from app.services import bank_statements
    client, entry, fy = closed["client"], closed["entry"], closed["fy"]
    _upload(client, entry.id, (PDF, "F123.pdf"))
    docs = client.get("/api/v1/documents?kind=entry_attachment").get_json()
    assert [d["name"] for d in docs["items"]] == ["F123.pdf"]
    content, _name = bank_statements.accountant_archive(fy, None, "test", date(2026, 1, 15))
    archive = zipfile.ZipFile(io.BytesIO(content))
    pieces = [n for n in archive.namelist() if n.startswith("pieces/")]
    assert "pieces/index.csv" in pieces and any(n.startswith("pieces/BQ/F123-") for n in pieces)
    assert "F123" in archive.read("pieces/index.csv").decode()
    assert "1 fichier(s)" in archive.read("LISEZMOI.txt").decode()


# ------------------------------------------------------------------ pièces en masse, par PieceRef (PA)

def _zip(**files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, body in files.items():
            archive.writestr(name, body)
    return buffer.getvalue()


def _match(client, fy_id, *files):
    data = {"files": [(io.BytesIO(body), name) for body, name in files]}
    return client.post(f"/api/v1/fiscal-years/{fy_id}/attachments/match", data=data, content_type="multipart/form-data")


def test_bulk_matching_statuses(closed):
    client, fy, journal, entry = closed["client"], closed["fy"], closed["journal"], closed["entry"]
    _entry(fy, journal, "F200")
    _entry(fy, journal, "F200")                                 # deux écritures : ambiguë
    _upload(client, entry.id, (PDF, "F123.pdf"))                # déjà jointe
    archive = _zip(**{"pieces/f123-2.pdf": PDF + b"2", "pieces/F123.pdf": PDF, "F200.pdf": PDF + b"x",
                      "INCONNU.pdf": PDF + b"y", "note.txt": b"texte", "__MACOSX/._F123.pdf": b"junk"})
    resp = _match(client, fy.id, (archive, "pieces.zip"), (PNG, " f123 .png"))
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    status = {i["name"]: i["status"] for i in body["items"]}
    assert status == {"f123-2.pdf": "matched", "F123.pdf": "duplicate", "F200.pdf": "ambiguous", "INCONNU.pdf": "orphan",
                      "note.txt": "invalid", " f123 .png": "matched"}
    assert body["counts"] == {"matched": 2, "ambiguous": 1, "orphan": 1, "duplicate": 1, "invalid": 1}
    assert EntryAttachment.query.count() == 1                    # rien de rattaché avant confirmation
    ambiguous = next(i for i in body["items"] if i["status"] == "ambiguous")
    assert len(ambiguous["candidates"]) == 2
    choices = [{"token": i["token"], "entry_id": i["entry_id"]} for i in body["items"] if i["status"] == "matched"]
    choices.append({"token": ambiguous["token"], "entry_id": ambiguous["candidates"][1]["id"]})
    orphan = next(i for i in body["items"] if i["status"] == "orphan")
    choices.append({"token": orphan["token"], "entry_id": entry.id})   # rattachée à la main
    done = client.post(f"/api/v1/fiscal-years/{fy.id}/attachments/attach", json={"items": choices}).get_json()
    assert done["attached"] == 4 and done["errors"] == []
    names = {a.name for a in EntryAttachment.query.filter_by(entry_id=entry.id)}
    assert names == {"F123.pdf", "f123-2.pdf", " f123 .png", "INCONNU.pdf"}
    assert {a.source for a in EntryAttachment.query.filter(EntryAttachment.name != "F123.pdf")} == {"bulk"}


def test_fec_archive_with_pieces(app, login_as):
    from test_fec_import import _fec_text, _post, _row
    client = login_as(is_admin=True)
    fec_body = _fec_text([
        _row("AC", "1", "20250105", "401", "Fournisseurs", "0,00", "100,00", "DUPONT", "Dupont SARL"),
        _row("AC", "1", "20250105", "60610000", "Eau", "100,00", "0,00"),
        _row("AC", "2", "20250210", "401", "Fournisseurs", "0,00", "50,00", "DUPONT", "Dupont SARL"),
        _row("AC", "2", "20250210", "60610000", "Eau", "50,00", "0,00"),
    ])
    archive = _zip(**{"808534283FEC20251231.txt": fec_body, "P1.pdf": PDF, "P2-1.pdf": PDF + b"1",
                      "P2-2.pdf": PDF + b"2", "P9.pdf": PDF + b"9"})
    analysis = _post(client, "/api/v1/imports/fec/analyze", archive, "reprise.zip").get_json()
    assert analysis["entries"] == 2
    assert analysis["pieces"] == {"files": 4, "matched": 3, "ambiguous": [], "orphans": ["P9.pdf"],
                                  "ambiguous_count": 0, "orphans_count": 1}
    resp = _post(client, "/api/v1/imports/fec", archive, "reprise.zip", mode="history",
                 start_date="2025-01-01", end_date="2025-12-31")
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["pieces"]["attached"] == 3 and body["pieces"]["left"] == ["P9.pdf"]
    assert "3 pièce(s) rattachée(s), 1 à rattacher" in body["notices"][0]["message"]
    by_entry = {e.reference: sorted(a.name for a in EntryAttachment.query.filter_by(entry_id=e.id))
                for e in JournalEntry.query.all()}
    assert by_entry == {"P1": ["P1.pdf"], "P2": ["P2-1.pdf", "P2-2.pdf"]}


def test_fec_archive_needs_one_fec(app, login_as):
    from test_fec_import import _post
    client = login_as(is_admin=True)
    resp = _post(client, "/api/v1/imports/fec/analyze", _zip(**{"P1.pdf": PDF}), "reprise.zip")
    assert resp.status_code == 422 and "un seul FEC" in resp.get_json()["error"]["message"]
