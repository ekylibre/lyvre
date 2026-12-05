"""Restauration Ekylibre, lots RE1 à RE3 (claudedocs/design_restauration_ekylibre.md) : profils, référentiel détecté,
TVA conservée, noms de tiers rendus uniques, états des écritures (Q4), script générique, à-nouveaux (RE2),
pièces de la période, emprunt et TVA étrangère (RE3), agronomie et reclassement des stocks (RE4).
Mini-dump fabriqué d'une ferme assujettie (aucune donnée réelle)."""
import zipfile
from datetime import date
from importlib import util

import pytest

from app.services.ekylibre import checks, profile, report
from app.services.ekylibre.data import WIDE_START, WIDE_UNTIL, EkyData
from app.services.ekylibre.mapping import Chart, chart_file, map_accounts
from app.services.ekylibre.reader import open_source
from test_ekylibre_import import copy_block

ACCOUNTS = [(1, "10100000", "Capital"), (2, "40100000001", "Coop"), (3, "41100000002", "Sarah"),
            (4, "41100000003", "Sarah"), (5, "41100000004", "sarah"), (6, "60110000", "Semences"),
            (7, "44566000", "TVA déductible"), (8, "51200000", "Banque"), (9, "70100000", "Ventes vin"),
            (10, "44571000", "TVA collectée"), (11, "16400000", "Emprunt"), (12, "44575992", "TVA belge collectée")]


def extras_sql():
    """Lot RE3 : emprunt, vente à taux belge, pièces (facture d'achat, relevé, pièce de vente non reprise)."""
    return [
        copy_block("taxes", ["id", "name", "amount", "country", "nature", "collect_account_id"], [
            (1, "TVA 10", "10.0000", "fr", "intermediate_vat", 10), (2, "Belgian VAT normal", "21.0000", "be", "normal_vat", 12)]),
        copy_block("sale_items", ["id", "sale_id", "label", "quantity", "unit_pretax_amount", "pretax_amount", "amount",
                                  "account_id", "tax_id"], [
            (1, 1, "Vin", "1", "10.00", "10.00", "12.10", 9, 2), (2, 2, "Vin", "1", "10.00", "10.00", "11.00", 9, 1)]),
        copy_block("loans", ["id", "name", "amount", "started_on", "repayment_duration", "repayment_period",
                             "interest_percentage", "loan_account_id", "lender_id", "state"], [
            (1, "Emprunt tracteur", "1000.00", "2025-02-01", "10", "month", "2.0000", 11, 1, "ongoing")]),
        copy_block("loan_repayments", ["id", "loan_id", "position", "due_on", "amount", "remaining_amount"], [
            (1, 1, 1, "2025-11-01", "101.00", "900.00"), (2, 1, 2, "2025-12-01", "101.00", "800.00"),
            (3, 1, 3, "2026-01-01", "101.00", "700.00")]),
        copy_block("bank_statements", ["id", "cash_id", "number", "started_on", "stopped_on"], [
            (1, 1, "R1", "2025-03-01", "2025-03-31"), (2, 1, "R0", "2024-03-01", "2024-03-31")]),
        copy_block("attachments", ["id", "resource_type", "resource_id", "document_id", "deleted_at"], [
            (1, "Purchase", 1, 7, None), (2, "BankStatement", 1, 8, None), (3, "BankStatement", 2, 9, None),
            (4, "Sale", 1, 10, None)]),
        copy_block("documents", ["id", "name", "file_file_name"], [
            (7, "Facture", "semences.pdf"), (8, "Relevé", "releve-2025-03.pdf"), (9, "Relevé", "releve-2024-03.pdf"),
            (10, "Facture V1", "V1.pdf")]),
    ]


def agronomy_sql():
    """Lot RE4 : activités, cultures, campagnes, inventaire 2025 passé en comptabilité (ancien plan agricole)."""
    return [
        copy_block("accounts", ["id", "number", "name"], [(13, "37600000", "Vin bouteille"), (14, "71376000", "Variation vin")]),
        copy_block("journal_entries", ["id", "journal_id", "financial_year_id", "number", "state", "printed_on", "name"], [
            (20, 1, 2, "INV1", "draft", "2025-12-31", "Inventaire 2025")]),
        copy_block("journal_entry_items", ["id", "entry_id", "account_id", "name", "real_debit", "real_credit", "position"], [
            (40, 20, 13, "Stock", "500.00", "0.00", 1), (41, 20, 14, "Variation", "0.00", "500.00", 2)]),
        copy_block("activities", ["id", "name", "family", "nature", "production_cycle", "size_indicator_name",
                                  "size_unit_name", "suspended"], [
            (1, "Vignes", "vine_farming", "main", "perennial", "net_surface_area", "hectare", "f"),
            (2, "Blé", "plant_farming", "main", "annual", "net_surface_area", "hectare", "f"),
            (3, "Gestion", "administering", "auxiliary", "perennial", None, None, "f")]),
        copy_block("campaigns", ["id", "harvest_year"], [(1, 2025), (2, 2026)]),
        copy_block("activity_productions", ["id", "activity_id", "campaign_id", "started_on", "stopped_on", "size_value", "state"], [
            (1, 1, None, "2010-11-01", "2040-10-31", "2.5000", "opened"), (2, 1, None, "2026-11-01", "2050-10-31", "1.0000", "opened"),
            (3, 2, 1, "2024-10-01", "2025-08-31", "1.2000", "opened"), (4, 2, 2, "2025-10-01", "2026-08-31", "0.5000", "opened")]),
        copy_block("product_nature_categories", ["id", "name", "stock_account_id", "stock_movement_account_id"], [(1, "Vin", 13, 14)]),
        copy_block("product_nature_variants", ["id", "name", "unit_name", "default_unit_name"], [(1, "Bouteille 75 cl", "Unité", "unity"),
                                                                                                 (2, "Vrac", "Hl", "liter")]),
        copy_block("products", ["id", "name", "variant_id", "category_id"], [(1, "Cuvée 2024 75 cl", 1, 1), (2, "Vrac 2024", 2, 1)]),
        copy_block("inventories", ["id", "name", "financial_year_id", "reflected", "journal_entry_id", "product_nature_category_id"], [
            (1, "2025 - Vin", 2, "t", 20, 1)]),
        copy_block("inventory_items", ["id", "inventory_id", "product_id", "actual_population", "unit_pretax_stock_amount"], [
            (1, 1, 1, "100.0000", "5.0000"), (2, 1, 2, "0.0000", "90.0000")]),
    ]


def build_sql(legal=None, extras=False, agronomy=False):
    return "\n".join([
        copy_block("preferences", ["id", "name", "string_value", "user_id"], [
            (1, "accounting_system", "fr_pcga", None), (2, "fiscal_position", "fr_ba_ir", None)]),
        copy_block("financial_years", ["id", "code", "started_on", "stopped_on", "state", "closed",
                                       "tax_declaration_frequency", "tax_declaration_mode"], [
            (1, "EX2024", "2024-01-01", "2024-12-31", "locked", "f", "quaterly", "debit"),
            (2, "EX2025", "2025-01-01", "2025-12-31", "opened", "f", "quaterly", "payment")]),
        copy_block("journals", ["id", "code", "name", "nature"], [
            (1, "BANQ", "Banque", "bank"), (2, "ACHA", "Achats", "purchases"), (3, "VENT", "Ventes", "sales")]),
        copy_block("accounts", ["id", "number", "name"], ACCOUNTS),
        copy_block("entities", ["id", "number", "full_name", "nature", "supplier", "client", "supplier_account_id",
                                "client_account_id", "of_company", "vat_subjected", "legal_position_code"], [
            (1, "00000001", "Coop", "organization", "t", "f", 2, None, "f", None, None),
            (2, "00000002", "Sarah", "contact", "f", "t", None, 3, "f", None, None),
            (3, "00000003", "Sarah", "contact", "f", "t", None, 4, "f", None, None),
            (4, "00000004", "sarah", "contact", "f", "t", None, 5, "f", None, None),
            (9, "00000009", "Domaine d'essai", "organization", "f", "f", None, None, "t", "t", legal)]),
        copy_block("entity_addresses", ["id", "entity_id", "canal", "by_default", "deleted_at", "mail_line_6"], [
            (1, 2, "mail", "t", None, "69001 LYON")]),
        copy_block("journal_entries", ["id", "journal_id", "financial_year_id", "number", "state", "printed_on", "name"], [
            (1, 1, 1, "BANQ1", "draft", "2024-02-01", "Apport"),
            (2, 2, 2, "ACHA1", "draft", "2025-03-10", "Semences"),
            (3, 3, 2, "VENT1", "draft", "2025-04-01", "Vente Sarah"),
            (4, 3, 2, "VENT2", "confirmed", "2025-04-02", "Vente Sarah Lyon"),
            (5, 3, 2, "VENT3", "draft", "2025-04-03", "Vente sarah"),
            (6, 3, 1, "VENT0", "draft", "2024-06-01", "Vente 2024")]),
        copy_block("journal_entry_items", ["id", "entry_id", "account_id", "name", "real_debit", "real_credit", "position"], [
            (1, 1, 8, "Apport", "1000.00", "0.00", 1), (2, 1, 1, "Apport", "0.00", "1000.00", 2),
            (3, 2, 6, "Semences", "100.00", "0.00", 1), (4, 2, 7, "TVA", "20.00", "0.00", 2), (5, 2, 2, "Coop", "0.00", "120.00", 3),
            (6, 3, 3, "Sarah", "11.00", "0.00", 1), (7, 3, 9, "Vin", "0.00", "10.00", 2), (8, 3, 10, "TVA", "0.00", "1.00", 3),
            (9, 4, 4, "Sarah", "11.00", "0.00", 1), (10, 4, 9, "Vin", "0.00", "10.00", 2), (11, 4, 10, "TVA", "0.00", "1.00", 3),
            (12, 5, 5, "sarah", "11.00", "0.00", 1), (13, 5, 9, "Vin", "0.00", "10.00", 2), (14, 5, 10, "TVA", "0.00", "1.00", 3),
            (15, 6, 8, "Vente", "300.00", "0.00", 1), (16, 6, 9, "Vente", "0.00", "300.00", 2)]),
        copy_block("purchases", ["id", "supplier_id", "number", "amount", "pretax_amount", "invoiced_at", "journal_entry_id",
                                 "tax_payability"], [(1, 1, "A1", "120.00", "100.00", "2025-03-10 00:00:00", 2, "at_invoicing")]),
        copy_block("sales", ["id", "number", "client_id", "state", "credit", "invoiced_at", "created_at", "amount",
                             "pretax_amount", "journal_entry_id"], [
            (1, "V1", 2, "invoice", "f", "2025-04-01 00:00:00", "2025-04-01 00:00:00", "11.00", "10.00", 3),
            (2, "V2", 3, "invoice", "f", "2025-04-02 00:00:00", "2025-04-02 00:00:00", "11.00", "10.00", 4),
            (3, "V3", 4, "invoice", "f", "2025-04-03 00:00:00", "2025-04-03 00:00:00", "11.00", "10.00", 5)]),
        copy_block("cashes", ["id", "name", "nature", "main_account_id", "journal_id"], [(1, "Banque", "bank_account", 8, 1)]),
        *(extras_sql() if extras else []),
        *(agronomy_sql() if agronomy else []),
    ]) + "\n"


def _archive(tmp_path, legal=None, extras=False, agronomy=False):
    path = tmp_path / f"ferme-{legal or 'x'}{'-plus' if extras else ''}{'-agro' if agronomy else ''}.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("ferme.sql", build_sql(legal, extras, agronomy))
        if extras:
            for doc, content in ((7, b"%PDF-1.4 facture"), (8, b"%PDF-1.4 releve"), (9, b"%PDF-1.4 ancien"), (10, b"%PDF-1.4 vente")):
                zf.writestr(f"files/attachments/documents/000/000/{doc:03d}/original.pdf", content)
    return path


@pytest.fixture()
def farm(tmp_path):
    return _archive(tmp_path)


def _data(farm):
    with open_source(farm) as source:
        return EkyData.load(source, WIDE_START, WIDE_UNTIL)


def test_standard_profile_is_detected_from_the_backup(farm):
    data = _data(farm)
    std = profile.standard(data)
    assert (std.chart, std.start, std.until) == ("agri", date(2025, 1, 1), date(2025, 12, 31))   # 1er exercice ouvert
    assert not std.absorb_purchase_vat and not std.land_reclass and std.validate_rule == "locked_years"
    assert profile.standard(data, all_history=True).start == date(2024, 1, 1)
    assert profile.standard(data, chart="societe").chart == "societe"
    sci = profile.sci()
    assert sci.is_sci and sci.absorb_purchase_vat and sci.land_reclass and sci.validate_rule == "confirmed"


def test_validation_rule_q4():
    std = profile.Profile(name="standard", chart="agri")
    assert std.should_validate({"state": "draft"}, {"state": "locked"})
    assert std.should_validate({"state": "confirmed"}, {"state": "opened"})
    assert not std.should_validate({"state": "draft"}, {"state": "opened"})
    assert not profile.sci().should_validate({"state": "draft"}, {"state": "locked"})   # EK2 inchangé


def test_vat_kept_and_names_made_unique(farm):
    data = _data(farm)
    std = profile.standard(data)
    data.set_period(std.start, std.until)
    targets = map_accounts(data, Chart.from_file(chart_file("agri")), {a[1] for a in ACCOUNTS}, absorb_vat=False)
    assert targets["44566000"].action != "vat"
    mapping = report.plan(data, Chart.from_file(chart_file("agri")), std)
    names = sorted(e.name for e in mapping["entities"].values())
    assert names == ["Coop", "Sarah (#00000003)", "Sarah (LYON)", "sarah (#00000004)"]
    results = {c.key: c for c in checks.run(data, std, mapping["entities"])}
    assert results["entity_names"].ok and len(results["entity_renamed"].details) == 3
    assert "conservée" in results["vat"].label and "opening" not in results
    assert results["states"].details == ["2025 brouillard : 3", "2025 validée : 1"]
    assert not {c.key: c for c in checks.run(data)}["entity_names"].ok   # sans dédoublonnage : bloquant


def test_restore_script_dry_run(farm, tmp_path):
    spec = util.spec_from_file_location("restore_ekylibre", "scripts/restore_ekylibre.py")
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out = tmp_path / "rapport.md"
    assert module.main([str(farm), "--dry-run", "--report", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "Profil : **standard**, référentiel `agri`" in text and "du 01/01/2025 au 31/12/2025" in text
    assert "TVA déductible des achats intégrée" not in text and "## Corrections prévues\n\nAucune." in text
    assert module.main([str(farm), "--dry-run", "--all-history", "--report", str(out)]) == 0
    assert "du 01/01/2024 au 31/12/2025" in out.read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        module.main([str(farm), "--dry-run", "--from-year", "2019"])
    with pytest.raises(SystemExit):
        module.main([str(farm)])   # import sans --meta-url ni --slug : refusé


def test_import_keeps_vat_and_marks_the_year_vat_liable(app, farm):
    from app.extensions import db
    from app.models import Account, FiscalYear, JournalEntry
    from app.services.ekylibre import importer
    for code, label in (("101", "Capital"), ("401", "Fournisseurs"), ("411", "Clients"), ("445", "État TVA"),
                        ("512", "Banque"), ("601", "Achats"), ("701", "Ventes")):
        db.session.add(Account(code=code, label=label, account_type="OTHER", is_header=True))
    db.session.commit()
    data = _data(farm)
    std = profile.standard(data)
    data.set_period(std.start, std.until)
    chart = Chart.from_database()
    plan = report.plan(data, chart, std)
    ctx = importer.run(data, plan["accounts"], plan["entities"], chart, profile=std)
    db.session.commit()
    purchase = JournalEntry.query.filter_by(source_ref="ACHA1").one()
    assert sorted((l.account.code, l.debit_cents, l.credit_cents) for l in purchase.lines) == [
        ("401001", 0, 12000), ("44566", 2000, 0), ("6011", 10000, 0)]          # TVA conservée
    assert ctx.vat_corrections == [] and FiscalYear.query.one().vat_liable
    assert JournalEntry.query.filter_by(source_ref="VENT2").one().is_validated     # confirmée
    assert not purchase.is_validated
    assert Account.query.filter_by(code="44566").one().parent.code == "445"
    fy = FiscalYear.query.one()
    assert (fy.vat_period, fy.vat_on_receipts) == ("quarterly", True)                # lot RE2 : réglages de TVA
    opening = JournalEntry.query.filter_by(source_ref="AN-EKYLIBRE").one()           # à-nouveaux calculés
    assert opening.entry_date == date(2025, 1, 1) and opening.source == "OPENING" and opening.is_validated  # 2024 verrouillé
    assert sorted((l.account.code, l.debit_cents, l.credit_cents) for l in opening.lines) == [
        ("101000", 0, 100000), ("12", 0, 30000), ("512000", 130000, 0)]
    assert any("Forme juridique absente" in n for n in ctx.notes)


def _import_with(app, archive):
    from app.extensions import db
    from app.models import Account
    from app.services.ekylibre import importer
    for code, label in (("101", "Capital"), ("108", "Exploitant"), ("11", "Report"), ("110", "RAN créditeur"),
                        ("119", "RAN débiteur"), ("12", "Résultat"), ("120", "Bénéfice"), ("129", "Perte"),
                        ("401", "Fournisseurs"), ("411", "Clients"), ("445", "État TVA"), ("512", "Banque"),
                        ("601", "Achats"), ("701", "Ventes")):
        db.session.add(Account(code=code, label=label, account_type="OTHER", is_header=code in ("101", "11", "401", "411", "445", "512", "601", "701")))
    db.session.commit()
    data = _data(archive)
    std = profile.standard(data)
    data.set_period(std.start, std.until)
    chart = Chart.from_database()
    plan = report.plan(data, chart, std)
    return importer.run(data, plan["accounts"], plan["entities"], chart, profile=std)


def test_opening_follows_the_legal_form(app, tmp_path):
    from app.models import JournalEntry
    ctx = _import_with(app, _archive(tmp_path, "EI"))
    lines = {l.account.code: l.credit_cents for l in JournalEntry.query.filter_by(source_ref="AN-EKYLIBRE").one().lines}
    assert lines["108"] == 30000 and "12" not in lines                                   # D-R1 : exploitant
    assert ctx.stats["opening_lines"] == 3


def test_opening_of_a_company(app, tmp_path):
    from app.models import JournalEntry
    _import_with(app, _archive(tmp_path, "EARL"))
    lines = {l.account.code: l.credit_cents for l in JournalEntry.query.filter_by(source_ref="AN-EKYLIBRE").one().lines}
    assert lines["120"] == 30000 and "110" not in lines                                  # bénéfice 2024 à affecter


def test_opening_check_and_cumulative_control(farm):
    from app.services.ekylibre import importer
    data = _data(farm)
    std = profile.standard(data)
    data.set_period(std.start, std.until)
    mapping = report.plan(data, Chart.from_file(chart_file("agri")), std)
    assert mapping["opening"].balances == {"51200000": 130000, "10100000": -100000}
    results = {c.key: c for c in checks.run(data, std, mapping["entities"])}
    assert results["opening_computed"].ok and "12 Résultat de l'exercice : -300.00 €" in results["opening_computed"].details
    assert importer.compare_balances.__doc__ and "RE-C6" in importer.compare_balances.__doc__


def _add_prior_entry(data, entry_id, number, printed_on, items):
    """Écriture antérieure ajoutée au mini-dump : `items` = (compte, débit, crédit) au format d'Ekylibre."""
    data.rows["journal_entries"].append({"id": entry_id, "journal_id": "2", "financial_year_id": "1", "number": number,
                                         "state": "closed", "printed_on": printed_on, "name": number})
    for position, (account, debit, credit) in enumerate(items, 1):
        data.rows["journal_entry_items"].append({"id": f"{entry_id}{position}", "entry_id": entry_id, "account_id": account,
                                                 "name": number, "real_debit": debit, "real_credit": credit,
                                                 "position": str(position)})
    data._index()


def test_opening_absorbs_a_rounding_residue(farm):
    """Montants à plus de deux décimales : l'écriture arrondie au centime n'est plus équilibrée ; l'écart va aux
    résultats antérieurs, signalé, et le contrôle bloquant passe."""
    data = _data(farm)
    _add_prior_entry(data, "90", "ACHA0", "2024-05-01", [("6", "10.0050", "0.0000"), ("7", "0.0050", "0.0000"),
                                                          ("2", "0.0000", "10.0100")])
    std = profile.standard(data)
    data.set_period(std.start, std.until)
    from app.services.ekylibre import opening
    computed = opening.compute(data)
    assert computed.total == 0
    assert any("Écart d'arrondi de 0.01 €" in n for n in computed.notes)
    results = {c.key: c for c in checks.run(data, std, report.plan(data, Chart.from_file(chart_file("agri")), std)["entities"])}
    assert results["opening_computed"].ok


def test_opening_beyond_the_rounding_tolerance_stays_blocking(farm):
    data = _data(farm)
    _add_prior_entry(data, "90", "ACHA0", "2024-05-01", [("6", "12.00", "0.00"), ("2", "0.00", "10.00")])
    std = profile.standard(data)
    data.set_period(std.start, std.until)
    from app.services.ekylibre import opening
    assert opening.compute(data).total == 200


def test_aberrant_prior_entry_can_be_excluded_from_the_opening(farm):
    """Inventaire aberrant d'un exercice ancien : écarté à la demande, signalé ; refusé s'il est dans la période."""
    data = _data(farm)
    _add_prior_entry(data, "91", "CLOT1", "2024-12-31", [("8", "165500000992617.6454", "0.0000"),
                                                          ("9", "0.0000", "165500000992617.6454")])
    std = profile.standard(data, excluded_entries=("CLOT1",))
    assert "CLOT1" in " ".join(std.describe())
    data.set_period(std.start, std.until)
    data.exclude_entries(std.excluded_entries)
    mapping = report.plan(data, Chart.from_file(chart_file("agri")), std)
    assert mapping["opening"].balances == {"51200000": 130000, "10100000": -100000}
    assert any("CLOT1 du 31/12/2024" in n for n in mapping["opening"].notes)
    with pytest.raises(ValueError, match="dans la période"):
        data.exclude_entries(("ACHA1",))
    with pytest.raises(ValueError, match="introuvable"):
        data.exclude_entries(("NOPE",))


def test_period_documents_loan_and_foreign_vat(app, tmp_path, monkeypatch):
    """Lot RE3 : pièces de la période (Q8), emprunt et TVA étrangère (D-R3) au rapport."""
    from app.extensions import db
    from app.models import Account, Purchase, SaleLine
    from app.models.bank_statement import BankStatement
    from app.services.ekylibre import importer
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    for code, label in (("101", "Capital"), ("164", "Emprunts"), ("401", "Fournisseurs"), ("411", "Clients"),
                        ("445", "État TVA"), ("512", "Banque"), ("601", "Achats"), ("701", "Ventes")):
        db.session.add(Account(code=code, label=label, account_type="OTHER", is_header=True))
    db.session.commit()
    archive = _archive(tmp_path, extras=True)
    data = _data(archive)
    std = profile.standard(data)
    assert std.attachments_from == 2025                                       # Q8 : 1re année reprise
    data.set_period(std.start, std.until)
    chart = Chart.from_database()
    plan = report.plan(data, chart, std)
    with open_source(archive) as source:
        ctx = importer.run(data, plan["accounts"], plan["entities"], chart, source=source,
                           attachments_from=std.attachments_from, profile=std)
    db.session.commit()
    assert Purchase.query.one().attachment_name == "semences.pdf"
    statement = BankStatement.query.one()                                     # 2024 hors période : non repris
    assert (statement.period, statement.source, statement.file_name) == (date(2025, 3, 1), "ekylibre", "releve-2025-03.pdf")
    assert ctx.stats["statement_files"] == 1 and ctx.stats["attachments"] == 1
    from app.models import Sale
    from app.services import sale_documents
    issued = Sale.query.filter(Sale.status != "draft").first()               # PDF de la vente émise par Ekylibre
    assert ctx.stats["sale_files"] == 1 and sale_documents.pdf_file(issued).read_bytes().startswith(b"%PDF")
    assert any("1 PDF de vente d'Ekylibre repris" in n for n in ctx.notes)
    assert not any("pièce(s) de vente" in n for n in ctx.notes)
    assert sorted(l.vat_rate_bp for l in SaleLine.query) == [1000, 2100]
    text = report.render(data, plan, [], str(archive), dry_run=False, imported=ctx, profile=std)
    loans = text.split("## Emprunts")[1].split("##")[0]
    assert "Emprunt tracteur" in loans and "| 10 mois |" in loans and "| 2 / 3 | 0 / 2 | 800,00 € |" in loans
    assert "⚠️" in loans                                                      # échéances échues non passées
    from app.models import Loan                                               # F7b : fiche et tableau d'Ekylibre
    assert not [n for n in ctx.notes if 'Emprunt' in n], ctx.notes
    loan = Loan.query.one()
    assert (loan.label, loan.lender, loan.principal_cents, loan.account.code[:3], loan.schedule_source) == (
        "Emprunt tracteur", "Coop", 100000, "164", "ekylibre")
    assert [(i.due_date, i.principal_cents, i.remaining_cents) for i in loan.installments][:2] == [
        (date(2025, 11, 1), 10100, 90000), (date(2025, 12, 1), 10100, 80000)]
    assert ctx.stats["loans"] == 1
    oss = text.split("## TVA étrangère des ventes (OSS)")[1].split("##")[0]
    assert "| BE | 21 % | 1 | 10,00 € | 2,10 € | 44575992 |" in oss and "| FR" not in oss
    assert "Relevé 03/2025 — Banque" in text


def test_agronomy_inventory_and_stock_reclass(app, tmp_path):
    """Lot RE4 : activités, campagnes, surfaces, dernier inventaire sans écriture, comptes de stock reclassés."""
    from app.extensions import db
    from app.models import Account, Activity, ActivityProduction, Campaign, JournalEntry, StockLine
    from app.services.ekylibre import importer
    for code, label, header in (("101", "Capital", True), ("164", "Emprunts", True), ("401", "Fournisseurs", True),
                                ("411", "Clients", True), ("445", "État TVA", True), ("512", "Banque", True),
                                ("601", "Achats", True), ("701", "Ventes", True), ("355", "Produits finis", True),
                                ("35513", "Produits finis transformés", False), ("713", "Variation", True),
                                ("71355", "Produits finis", False)):
        db.session.add(Account(code=code, label=label, account_type="OTHER", is_header=header))
    db.session.commit()
    archive = _archive(tmp_path, agronomy=True)
    data = _data(archive)
    std = profile.standard(data)
    assert std.stock_reclass and std.agronomy == profile.AGRONOMY
    data.set_period(std.start, std.until)
    chart = Chart.from_database()
    plan = report.plan(data, chart, std)
    assert (plan["accounts"]["37600000"].code, plan["accounts"]["37600000"].action) == ("35513", "reclass")
    assert plan["accounts"]["71376000"].code == "71355"
    ctx = importer.run(data, plan["accounts"], plan["entities"], chart, profile=std)
    db.session.commit()
    inv = JournalEntry.query.filter_by(source_ref="INV1").one()
    assert sorted((l.account.code, l.debit_cents, l.credit_cents) for l in inv.lines) == [("35513", 50000, 0), ("71355", 0, 50000)]
    assert inv.source != "STOCK"                                              # D-R2 révisé : rien de marqué
    vines = Activity.query.filter_by(ekylibre_id=1).one()
    assert (vines.unit, vines.cycle, vines.workshop.family) == ("hectare", "perennial", "vine_farming")
    assert Activity.query.filter_by(ekylibre_id=3).one().unit == "unity"
    assert [c.year for c in Campaign.query.order_by(Campaign.year)] == [2025]
    measures = {(p.activity.name, p.campaign.year): (float(p.measure), p.measure_source) for p in ActivityProduction.query}
    assert measures == {("Vignes", 2025): (2.5, "ekylibre"), ("Blé", 2025): (1.2, "ekylibre")}
    line = StockLine.query.one()                                              # article compté à zéro : écarté
    assert (line.account.code, line.variation_account.code, float(line.quantity), line.unit, line.value_cents) == (
        "35513", "71355", 100.0, "unit", 50000)
    assert ctx.stats["stock_lines"] == 1 and any("compté(s) à zéro" in n for n in ctx.notes)
    text = report.render(data, plan, [], str(archive), dry_run=False, imported=ctx, profile=std)
    assert "## Reclassement des comptes de stock" in text and "| 37600000 | Vin bouteille | 35513 |" in text
    assert "| Vignes | vine_farming | main | perennial | 2,50 |" in text
    assert "| 35513 (37600000) | 500,00 € | 500,00 € | 0,00 € |" in text               # inventaire = solde : neutre


def shipments_sql():
    """Lot L5 (design_livraisons.md § 9) : colis sortants — facturé (V1, lien par article), à facturer, brouillon,
    non facturé avant la période (compté), réception (ignorée)."""
    return [
        copy_block("units", ["id", "name"], [(1, "Bouteille")]),
        copy_block("product_nature_variants", ["id", "name", "unit_name"], [(3, "Vin rouge 75 cl", "Unité")]),
        copy_block("sale_items", ["id", "sale_id", "variant_id", "label", "quantity", "unit_pretax_amount", "pretax_amount",
                                  "amount", "account_id", "tax_id"], [(5, 1, 3, "Vin", "1", "10.00", "10.00", "11.00", 9, None)]),
        copy_block("parcels", ["id", "number", "type", "recipient_id", "sale_id", "state", "planned_at", "given_at",
                               "delivery_mode", "reference_number"], [
            (1, "BL-EKY-1", "Shipment", 2, 1, "given", "2025-03-30 08:00:00", "2025-03-30 09:00:00", "us", "CMD-1"),
            (2, "BL-EKY-2", "Shipment", 3, None, "given", "2025-06-01 08:00:00", "2025-06-01 09:00:00", "transporter", None),
            (3, "BL-EKY-3", "Shipment", 3, None, "draft", "2025-07-01 08:00:00", None, "us", None),
            (4, "BL-EKY-0", "Shipment", 2, None, "given", "2024-05-01 08:00:00", "2024-05-01 09:00:00", "us", None),
            (5, "REC-1", "Reception", 1, None, "given", "2025-05-01 08:00:00", "2025-05-01 09:00:00", "us", None)]),
        copy_block("parcel_items", ["id", "parcel_id", "variant_id", "sale_item_id", "conditioning_quantity",
                                    "conditioning_unit_id", "unit_pretax_sale_amount", "product_name"], [
            (1, 1, 3, None, "1.0", 1, "10.00", None), (2, 2, 3, None, "6.0", 1, "9.50", None),
            (3, 3, 3, None, "2.0", 1, None, None), (4, 4, 3, None, "3.0", 1, "9.00", None),
            (5, 5, 3, None, "100.0", 1, "1.00", None)]),
    ]


def test_shipments_become_delivery_notes(app, tmp_path):
    from app.models import DeliveryNote, Product, Sale
    archive = tmp_path / "ferme-livraisons.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("ferme.sql", build_sql().rstrip("\n") + "\n" + "\n".join(shipments_sql()) + "\n")
    ctx = _import_with(app, archive)
    notes = {n.external_ref: n for n in DeliveryNote.query}
    assert set(notes) == {"BL-EKY-1", "BL-EKY-2", "BL-EKY-3"}                    # réception et 2024 écartées
    invoiced = notes["BL-EKY-1"]
    sale = Sale.query.filter_by(number="V1").one()
    assert invoiced.status == "delivered" and invoiced.number == "BL-EKY-1" and invoiced.invoice_id == sale.id
    assert invoiced.customer_reference == "CMD-1" and invoiced.source == "ekylibre"
    assert invoiced.lines[0].invoice_line_id == sale.lines[0].id               # retrouvée par l'article
    to_invoice = notes["BL-EKY-2"]
    assert to_invoice.status == "delivered" and to_invoice.invoice_id is None and to_invoice.mode == "carrier"
    assert (to_invoice.lines[0].quantity_milli, to_invoice.lines[0].unit, to_invoice.lines[0].unit_price_cents) == (6000, "Bouteille", 950)
    draft = notes["BL-EKY-3"]
    assert draft.status == "draft" and draft.number is None and draft.lines[0].unit_price_cents is None
    product = Product.query.filter_by(name="Vin rouge 75 cl").one()
    assert product.kind == "sale" and product.sale_price_cents == 1000 and product.sale_account.code.startswith("701")
    assert all(l.product_id == product.id for n in notes.values() for l in n.lines)
    assert ctx.stats["delivery_notes"] == 3 and ctx.stats["delivery_notes_invoiced"] == 1
    assert any("1 bon(s) de livraison Ekylibre livré(s) et jamais facturé(s)" in n for n in ctx.notes)


def test_asset_account_without_movement_is_mapped(tmp_path):
    """Fiche d'immobilisation sur un compte sans mouvement dans la période (23 « en cours ») : le compte est repris,
    sinon l'import échoue sur « compte non repris » (reprise EARL, 04/12/2026)."""
    path = tmp_path / "ferme-immo.zip"
    sql = build_sql(None, False, False) + "\n".join([
        copy_block("accounts", ["id", "number", "name"], [(30, "23000000", "Immobilisations en cours")]),
        copy_block("fixed_assets", ["id", "name", "depreciable_amount", "depreciation_method", "started_on",
                                    "asset_account_id", "state"], [(1, "Moulin", "2000.00", "linear", "2024-06-01", 30,
                                                                    "in_use")]),
    ]) + "\n"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("ferme.sql", sql)
    data = _data(path)
    std = profile.standard(data)
    data.set_period(std.start, std.until)
    mapping = report.plan(data, Chart.from_file(chart_file("agri")), std)
    assert "23000000" in mapping["accounts"]


# ------------------------------------------------------------------ reports d'Ekylibre (écart Graines et Pépins, 04/12/2026)

def _add_entry(data, entry_id, journal, printed_on, name, items, fy="1"):
    """Écriture ajoutée au mini-dump dans le journal `journal` (créé au besoin) ; `items` = (compte, débit, crédit)."""
    if not any(j["code"] == journal for j in data.rows["journals"]):
        data.rows["journals"].append({"id": f"j{journal}", "code": journal, "name": journal, "nature": "various"})
    journal_id = next(j["id"] for j in data.rows["journals"] if j["code"] == journal)
    data.rows["journal_entries"].append({"id": entry_id, "journal_id": journal_id, "financial_year_id": fy,
                                         "number": f"{journal}{entry_id}", "state": "closed", "printed_on": printed_on,
                                         "name": name})
    for position, (account, debit, credit) in enumerate(items, 1):
        data.rows["journal_entry_items"].append({"id": f"{entry_id}{position}", "entry_id": entry_id, "account_id": account,
                                                 "name": name, "real_debit": debit, "real_credit": credit,
                                                 "position": str(position)})
    data._index()


def test_accountant_opening_in_an_od_is_the_opening(farm):
    """« A nouveau CER 1.1.2025 » saisi en OD au premier jour : c'est l'ouverture, aucun à-nouveau n'est calculé
    (sinon les soldes sont comptés deux fois)."""
    from app.services.ekylibre import opening
    data = _data(farm)
    _add_entry(data, "95", "OPER", "2025-01-01", "A nouveau CER 1.1.2025", [("8", "1300.00", "0.00"), ("1", "0.00", "1300.00")],
               fy="2")
    std = profile.standard(data)
    data.set_period(std.start, std.until)
    assert [e["number"] for e in checks.opening_entries(data)] == ["OPER95"]
    assert opening.needed(data, std) is False
    assert not checks.is_opening(data, {**data.get("journal_entries", "95"), "printed_on": "2025-03-01"})  # hors 1er jour


def test_computed_opening_starts_from_the_last_report(farm):
    """Exercice clôturé dans Ekylibre (report REPO au 01/01/2024) : le cumul repart du report, les lignes antérieures
    y sont résumées."""
    from app.services.ekylibre import opening
    data = _data(farm)
    _add_entry(data, "96", "REPO", "2024-01-01", "A nouveau au 1-1-2024", [("8", "500.00", "0.00"), ("1", "0.00", "500.00")])
    _add_entry(data, "97", "OPER", "2023-06-01", "Ancienne écriture", [("8", "999.00", "0.00"), ("1", "0.00", "999.00")])
    std = profile.standard(data)
    data.set_period(std.start, std.until)
    assert opening.last_report(data) == date(2024, 1, 1)
    computed = opening.compute(data)
    assert computed.balances == {"51200000": 180000, "10100000": -150000}       # 500 + 1000 + 300 ; 999 écarté
    assert any("report d'Ekylibre du 01/01/2024" in n for n in computed.notes)


def contacts_sql():
    """Coordonnées des tiers, caisse en espèces, article vendu et PDF de vente rattaché par sa clé (sans pièce jointe)."""
    return [
        copy_block("accounts", ["id", "number", "name"], [(15, "53000000", "Caisse")]),
        copy_block("journal_entries", ["id", "journal_id", "financial_year_id", "number", "state", "printed_on", "name"], [
            (30, 1, 2, "CAIS1", "draft", "2025-05-01", "Retrait")]),
        copy_block("journal_entry_items", ["id", "entry_id", "account_id", "name", "real_debit", "real_credit", "position"], [
            (50, 30, 15, "Caisse", "50.00", "0.00", 1), (51, 30, 8, "Banque", "0.00", "50.00", 2)]),
        copy_block("cashes", ["id", "name", "nature", "main_account_id", "journal_id"], [(2, "Caisse du marché", "cash_box", 15, 1)]),
        copy_block("entity_addresses", ["id", "entity_id", "canal", "by_default", "deleted_at", "coordinate"], [
            (2, 2, "email", "f", None, "compta@exemple.test"), (3, 2, "email", "t", None, "sarah@exemple.test"),
            (4, 2, "phone", "t", None, "05 00 00 00 00"), (5, 2, "mobile", "f", None, "06 00 00 00 00"),
            (6, 2, "email", "f", "2024-01-01 00:00:00", "ancienne@exemple.test")]),
        copy_block("units", ["id", "name"], [(1, "Bouteille")]),
        copy_block("product_nature_variants", ["id", "name", "unit_name", "default_unit_name"], [(5, "Vin rouge 75 cl", "Unité", "unity")]),
        copy_block("sale_items", ["id", "sale_id", "label", "quantity", "unit_pretax_amount", "pretax_amount", "amount",
                                  "account_id", "variant_id", "conditioning_unit_id"], [
            (3, 2, "Vin rouge", "2", "5.00", "10.00", "11.00", 9, 5, 1)]),
        copy_block("documents", ["id", "name", "file_file_name", "nature", "key", "created_at"], [
            (21, "Facture de vente - V2", "Facture de vente - V2.pdf", "sales_invoice", "V2", "2025-04-05 10:00:00"),
            (20, "Facture de vente - V2", "Facture de vente - V2.pdf", "sales_invoice", "V2", "2025-04-02 10:00:00"),
            (22, "Commande de vente - V2", "Commande.pdf", "sales_order", "V2", "2025-04-01 10:00:00")]),
    ]


def test_contacts_cash_box_products_and_sale_pdf(app, tmp_path, monkeypatch):
    """E-mails et téléphones des tiers, caisse, articles vendus en produits, PDF de la facture émise par Ekylibre."""
    from app.extensions import db
    from app.models import Account, BankAccount, Entity, Product, Sale, SaleLine
    from app.services import sale_documents
    from app.services.ekylibre import importer
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    for code, label in (("101", "Capital"), ("401", "Fournisseurs"), ("411", "Clients"), ("445", "État TVA"),
                        ("512", "Banque"), ("53", "Caisse"), ("601", "Achats"), ("701", "Ventes")):
        db.session.add(Account(code=code, label=label, account_type="OTHER", is_header=True))
    db.session.commit()
    archive = tmp_path / "ferme-contacts.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("ferme.sql", build_sql() + "\n".join(contacts_sql()) + "\n")
        for doc, content in ((20, b"%PDF-1.4 originale"), (21, b"%PDF-1.4 reimpression"), (22, b"%PDF-1.4 commande")):
            zf.writestr(f"files/attachments/documents/000/000/{doc:03d}/original.pdf", content)
    data = _data(archive)
    std = profile.standard(data)
    data.set_period(std.start, std.until)
    chart = Chart.from_database()
    plan = report.plan(data, chart, std)
    with open_source(archive) as source:
        ctx = importer.run(data, plan["accounts"], plan["entities"], chart, source=source,
                           attachments_from=std.attachments_from, profile=std)
    db.session.commit()
    sarah = Entity.query.filter(Entity.email.isnot(None)).one()
    assert (sarah.email, sarah.billing_emails) == ("sarah@exemple.test", "compta@exemple.test")   # supprimée ignorée
    assert "Téléphone : 05 00 00 00 00, 06 00 00 00 00" in sarah.notes
    cash = BankAccount.query.filter_by(kind="cash").one()
    assert (cash.label, cash.account.code) == ("Caisse du marché", "530")
    product = Product.query.one()
    assert (product.name, product.unit, product.sale_price_cents, product.kind) == ("Vin rouge 75 cl", "Bouteille", 500, "sale")
    assert SaleLine.query.filter_by(product_id=product.id).one().unit == "Bouteille"
    v2 = Sale.query.filter_by(number="V2").one()
    assert sale_documents.pdf_file(v2).read_bytes() == b"%PDF-1.4 originale"        # la plus ancienne impression
    assert Sale.query.filter(Sale.pdf_path.isnot(None)).count() == 1                  # V1, V3 : pas de PDF
    assert any("1 PDF de vente d'Ekylibre repris" in n and "1 réimpression" in n for n in ctx.notes)
    assert any("2 vente(s) émise(s) sans PDF" in n for n in ctx.notes)
