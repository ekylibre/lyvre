"""Constructeurs des éditions comptables : un `ReportDoc` par édition, à partir des mêmes services que l'écran
(lot B, claudedocs/design_editions_exports.md § 4). Les rendus ne connaissent pas les éditions."""
import re
import unicodedata
from collections import defaultdict
from datetime import datetime

from app.extensions import db
from app.models import Account, FiscalYear, Journal, JournalEntry, JournalLine, Lettering
from app.services import balance as balance_service
from app.services import organization as organization_service

from .model import (BALANCE, CODE, DATE, DEFINITIVE, MONEY, PROVISIONAL, TEXT, Block, Column, ReportDoc, Row,
                    Section)


class EditionError(LookupError):
    pass


# Composantes des soldes intermédiaires, indentées comme à l'écran (frontend/src/features/reports/SigPage.tsx).
SIG_COMPONENTS = frozenset({"consommations", "subventions", "impots_taxes", "charges_personnel", "ventes_marchandises",
                            "cout_marchandises", "production_vendue", "production_stockee", "production_immobilisee",
                            "ressources_associatives"})


def _slug(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", folded).strip("-") or "lyvre"


def _instance_slug() -> str:
    from app.tenant import current_instance
    instance = current_instance()
    return instance.slug if instance is not None else "lyvre"


def _organization() -> dict:
    org = organization_service.get()
    address = " ".join(p for p in (org.address_line1, org.postal_code, org.city) if p)
    return {"name": org.name or "", "siren": org.siren or "", "address": address}


def status(fy: FiscalYear) -> str:
    """DÉFINITIF si l'exercice est clôturé sans brouillard, PROVISOIRE sinon (F1.3)."""
    drafts = db.session.query(JournalEntry.id).filter(JournalEntry.fiscal_year_id == fy.id,
                                                      JournalEntry.validation_number.is_(None)).first()
    return DEFINITIVE if fy.closed and drafts is None else PROVISIONAL


def _doc(edition: str, title: str, fy: FiscalYear, blocks: list[Block], *, orientation="portrait",
         suffix: str | None = None, subtitle: str | None = None) -> ReportDoc:
    parts = [edition, _instance_slug(), _slug(fy.label)] + ([_slug(suffix)] if suffix else [])
    return ReportDoc(edition=edition, title=title, status=status(fy), organization=_organization(),
                     period=(fy.start_date, fy.end_date), fiscal_year=fy.label, blocks=blocks,
                     orientation=orientation, filename="_".join(parts), subtitle=subtitle,
                     generated_at=datetime.now())


# ------------------------------------------------------------------ balance

def balance(fy: FiscalYear, prev, params: dict, chart: str) -> ReportDoc:
    sort, descending = balance_service.parse_sort(params.get("sort"))
    result = balance_service.build(fy.id, sort, descending, balance_service.parse_subtotals(params.get("subtotals")))
    columns = [Column("code", "Compte", CODE, 24), Column("label", "Libellé"),
               Column("debit_cents", "Débit", MONEY, 27), Column("credit_cents", "Crédit", MONEY, 27),
               Column("balance_debit_cents", "Solde débiteur", MONEY, 27),
               Column("balance_credit_cents", "Solde créditeur", MONEY, 27)]
    rows = [Row(line.kind if line.kind != "account" else "row",
                {"code": line.code if line.kind == "account" else "", "label": line.label, **line.sums.as_dict()},
                carry=line.kind == "account")
            for line in result.lines]
    subtitle = None if result.balanced else (
        f"Balance déséquilibrée : écart de {result.gaps['movements'] / 100:.2f} € entre débit et crédit")
    return _doc("balance", "Balance", fy, [Block(columns, [Section(rows=rows)], carry="page")], subtitle=subtitle)


# ------------------------------------------------------------------ grand livre

def _counterpart(line: JournalLine, siblings: list[JournalLine], codes: dict) -> str:
    """Compte de l'autre ligne s'il n'y en a qu'une ; sinon celui du plus fort montant de sens opposé."""
    others = [s for s in siblings if s.id != line.id and s.account_id != line.account_id]
    if not others:
        return ""
    if len({s.account_id for s in others}) == 1:
        return codes.get(others[0].account_id, "")
    debit = line.debit_cents > 0
    opposite = [s for s in others if (s.credit_cents if debit else s.debit_cents) > 0] or others
    best = max(opposite, key=lambda s: s.credit_cents if debit else s.debit_cents)
    return codes.get(best.account_id, "")


def grand_livre(fy: FiscalYear, prev, params: dict, chart: str) -> ReportDoc:
    account_id = params.get("account_id")
    account = None
    if account_id:
        account = db.session.get(Account, int(account_id)) if str(account_id).isdigit() else None
        if account is None:
            raise EditionError("Compte introuvable.")
    query = (db.session.query(JournalLine, JournalEntry)
             .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
             .filter(JournalEntry.fiscal_year_id == fy.id))
    all_lines = query.all()
    by_entry = defaultdict(list)
    for line, _entry in all_lines:
        by_entry[line.entry_id].append(line)
    accounts = {a.id: a for a in Account.query.all()}
    codes = {i: a.code for i, a in accounts.items()}
    journals = {j.id: j.code for j in Journal.query.all()}
    letterings = {lt.id: lt.code for lt in Lettering.query.all()}

    per_account = defaultdict(list)
    for line, entry in all_lines:
        if account is None or line.account_id == account.id:
            per_account[line.account_id].append((line, entry))

    sections = []
    for acc_id in sorted(per_account, key=lambda i: codes.get(i, "")):
        acc = accounts[acc_id]
        items = sorted(per_account[acc_id], key=lambda le: (le[1].entry_date, le[1].id, le[0].id))
        running, debit, credit, rows = 0, 0, 0, []
        for line, entry in items:
            running += line.debit_cents - line.credit_cents
            debit += line.debit_cents
            credit += line.credit_cents
            rows.append(Row("row", {
                "journal": journals.get(entry.journal_id, ""), "reference": entry.reference or "",
                "date": entry.entry_date, "counterpart": _counterpart(line, by_entry[line.entry_id], codes),
                "label": line.label or entry.description or "", "lettering": letterings.get(line.lettering_id, ""),
                "debit_cents": line.debit_cents, "credit_cents": line.credit_cents, "running_cents": running,
            }, carry=True))
        totals = {"debit_cents": debit, "credit_cents": credit, "running_cents": running}
        sections.append(Section(title=f"{acc.code}   {acc.label}", key=acc.code, label=acc.label, rows=rows,
                                footer=[Row("footer", {"label": "Total mouvements", **totals}),
                                        Row("footer", {"label": "Cumul à ce jour", **totals})]))
    columns = [Column("journal", "Jnl", CODE, 10), Column("reference", "Pièce", CODE, 22),
               Column("date", "Date", DATE, 16), Column("counterpart", "Contrep.", CODE, 18),
               Column("label", "Libellé"), Column("lettering", "Let.", CODE, 9),
               Column("debit_cents", "Débit", MONEY, 23), Column("credit_cents", "Crédit", MONEY, 23),
               Column("running_cents", "Solde", BALANCE, 26)]
    block = Block(columns, sections, carry="section", section_columns=("Compte", "Intitulé du compte"))
    return _doc("grand-livre", "Grand livre", fy, [block], suffix=account.code if account else None)


# ------------------------------------------------------------------ états (bilan, compte de résultat, SIG)

def _statement_columns(fy, prev, split=False, variation=False, ratio=False) -> list[Column]:
    """Colonnes d'un état : libellé, (brut, amortissements), N, (% du CA), N-1, (variation en valeur et en %)."""
    columns = [Column("label", "")]
    if split:
        columns += [Column("gross", "Brut", MONEY, 27), Column("depreciation", "Amort. et dépréc.", MONEY, 27)]
    columns.append(Column("n", f"{'Net ' if split else ''}{fy.label}", MONEY, 27))
    if ratio:
        columns.append(Column("ratio", "% CA", TEXT, 18, align_right=True))
    if prev is not None:
        columns.append(Column("p", prev.label, MONEY, 27))
        if variation:
            columns += [Column("var", "Variation", MONEY, 25), Column("var_pct", "Var. %", TEXT, 19, align_right=True)]
    return columns


def percent(part, whole) -> str:
    """« 12,3 % » ; vide sans montant ou sur une base de moins d'un euro (invisible à l'euro près)."""
    if not part or whole is None or abs(whole) < 100:
        return ""
    return f"{part * 100 / abs(whole):.1f} %".replace(".", ",")


def _statement_rows(lines, base=None) -> list[Row]:
    """Lignes d'un état ; variation N / N-1 (en valeur et en %) et part du chiffre d'affaires `base`."""
    rows = []
    for line in lines:
        if line.get("unallocated") and not line.get("n") and not line.get("p"):
            continue
        n, p = line.get("n"), line.get("p")
        var = n - p if n is not None and p is not None and line["kind"] not in ("section", "subhead") else None
        rows.append(Row(line["kind"], {"label": line["label"], "n": n, "p": p,
                                       "gross": line.get("gross"), "depreciation": line.get("depreciation"),
                                       "var": var, "var_pct": percent(var, p),
                                       "ratio": percent(n, base) if base and line["kind"] not in ("section", "subhead") else ""},
                        indent=line.get("indent") or 0))
    return rows


def bilan(fy: FiscalYear, prev, params: dict, chart: str) -> ReportDoc:
    from app.services.reports import bilan_layout_key, build_bilan
    data = build_bilan(fy, prev, bilan_layout_key(chart))
    split = any("gross" in line for line in data["actif"])
    blocks = [
        Block(_statement_columns(fy, prev, split), [Section(rows=_statement_rows(data["actif"]))], title="Actif"),
        Block(_statement_columns(fy, prev), [Section(rows=_statement_rows(data["passif"]))], title="Passif"),
    ]
    return _doc("bilan", "Bilan", fy, blocks)


def compte_resultat(fy: FiscalYear, prev, params: dict, chart: str) -> ReportDoc:
    from app.services.reports import build_compte_resultat, compte_resultat_rows
    lines = []
    for kind, label, n, p in compte_resultat_rows(build_compte_resultat(fy, prev, chart), chart):
        lines.append({"kind": kind, "label": label.strip(), "indent": (len(label) - len(label.lstrip())) // 2,
                      "n": n, "p": p})
    variation = params.get("variation") in ("1", "true")
    block = Block(_statement_columns(fy, prev, variation=variation), [Section(rows=_statement_rows(lines))])
    return _doc("compte-de-resultat", "Compte de résultat", fy, [block])


def sig(fy: FiscalYear, prev, params: dict, chart: str) -> ReportDoc:
    from app.services import sig as sig_service
    computed = sig_service.compute(fy, prev, chart)
    lines = [{**r, "indent": 1 if r.get("key") in SIG_COMPONENTS else 0} for r in computed]
    variation = params.get("variation") in ("1", "true")
    base = _turnover(computed) if variation else None
    block = Block(_statement_columns(fy, prev, variation=variation, ratio=variation),
                  [Section(rows=_statement_rows(lines, base))])
    return _doc("sig", "Soldes intermédiaires de gestion", fy, [block])


def _turnover(rows) -> int | None:
    """Chiffre d'affaires des SIG : ventes de marchandises et production vendue, sinon production de l'exercice."""
    values = {r.get("key"): r.get("n") or 0 for r in rows}
    if "production_vendue" in values:
        return values.get("ventes_marchandises", 0) + values["production_vendue"]
    return values.get("production")


def living_assets(fy: FiscalYear, prev, params: dict, chart: str) -> ReportDoc:
    from app.services import agri_reports
    if chart != "agri":
        raise EditionError("État réservé aux exploitations agricoles.")
    data = agri_reports.living_assets_table(fy, prev)
    rows = []
    for group in data["groups"]:
        rows.append(Row("subhead", {"label": group["label"]}))
        rows += [Row("row", {"label": r["label"], "opening": r["opening"], "closing": r["closing"]}, indent=1)
                 for r in group["rows"]]
        rows.append(Row("total", {"label": f"Total {group['label'].lower()}", **group["total"]}))
    rows.append(Row("result", {"label": "Total des biens vivants et en-cours", **data["total"]}))
    columns = [Column("label", ""), Column("opening", f"Ouverture {fy.start_date:%d/%m/%Y}", MONEY, 34),
               Column("closing", f"Clôture {fy.end_date:%d/%m/%Y}", MONEY, 34)]
    return _doc("living-assets", "Biens vivants et en-cours", fy, [Block(columns, [Section(rows=rows)])])


BUILDERS = {
    "balance": balance, "grand-livre": grand_livre, "bilan": bilan, "compte-de-resultat": compte_resultat,
    "sig": sig, "living-assets": living_assets,
}


def _register_lot_d():
    from .registers import BUILDERS as LOT_D   # journaux, balance âgée, immobilisations, amortissements, stocks
    BUILDERS.update(LOT_D)


_register_lot_d()


def build(edition: str, fy: FiscalYear, prev: FiscalYear | None, params: dict, chart: str) -> ReportDoc:
    """Document de l'édition. `params` : ceux de l'écran (`sort`, `subtotals`, `account_id`) ; `chart` : référentiel
    de l'instance. `EditionError` (édition inconnue, compte introuvable, état hors référentiel), `BalanceError`."""
    builder = BUILDERS.get(edition)
    if builder is None:
        raise EditionError("Édition inconnue.")
    return builder(fy, prev, params, chart)
