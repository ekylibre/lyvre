"""Éditions du lot D (F5 de claudedocs/besoins_editions_comptables_exports.md) : journaux, balance âgée des tiers,
liste des immobilisations, simulation des amortissements, détail des stocks. Même forme que les éditions du lot B
(`ReportDoc`) : mêmes rendus PDF / tableur, même écran générique."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from app.extensions import db
from app.models import Account, Asset, Entity, FiscalYear, Journal, JournalEntry, JournalLine, Lettering

from .editions import EditionError, _doc
from .model import CODE, DATE, MONEY, QUANTITY, TEXT, Block, Column, Row, Section

MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre")


def _date_param(params: dict, key: str, default: date, fy: FiscalYear) -> date:
    raw = params.get(key)
    if not raw:
        return default
    try:
        value = date.fromisoformat(raw)
    except ValueError:
        raise EditionError(f"Date invalide : {raw}.") from None
    if not fy.start_date <= value <= fy.end_date:
        raise EditionError("La date doit être dans l'exercice.")
    return value


def _sums(rows) -> dict:
    return {"debit_cents": sum(r.cells.get("debit_cents") or 0 for r in rows),
            "credit_cents": sum(r.cells.get("credit_cents") or 0 for r in rows)}


# ------------------------------------------------------------------ journaux (F5.1)

def journals(fy: FiscalYear, prev, params: dict, chart: str):
    """Écritures par journal puis par écriture, total par écriture et par journal, report par journal.
    `journal_id` (tous sinon), `start`, `end` (dans l'exercice), `centralized=1` : un total par journal et par mois."""
    start = _date_param(params, "start", fy.start_date, fy)
    end = _date_param(params, "end", fy.end_date, fy)
    if end < start:
        raise EditionError("La date de fin précède la date de début.")
    journal = None
    if params.get("journal_id"):
        journal = db.session.get(Journal, int(params["journal_id"])) if str(params["journal_id"]).isdigit() else None
        if journal is None:
            raise EditionError("Journal introuvable.")
    query = JournalEntry.query.filter(JournalEntry.fiscal_year_id == fy.id, JournalEntry.entry_date >= start,
                                      JournalEntry.entry_date <= end)
    if journal is not None:
        query = query.filter(JournalEntry.journal_id == journal.id)
    by_journal = defaultdict(list)
    for entry in query.all():
        by_journal[entry.journal_id].append(entry)
    journal_list = sorted((db.session.get(Journal, j) for j in by_journal), key=lambda j: j.code)
    codes = {a.id: a.code for a in Account.query.all()}
    centralized = params.get("centralized") in ("1", "true")
    sections = []
    for jnl in journal_list:
        items = sorted(by_journal[jnl.id], key=lambda e: (e.entry_date, e.validation_number is None,
                                                          e.validation_number or 0, e.id))
        rows = []
        if centralized:
            months = defaultdict(lambda: [0, 0])
            for entry in items:
                month = months[(entry.entry_date.year, entry.entry_date.month)]
                for line in entry.lines:
                    month[0] += line.debit_cents
                    month[1] += line.credit_cents
            rows = [Row("row", {"label": f"{MONTHS[m - 1].capitalize()} {y}", "debit_cents": d, "credit_cents": c},
                        carry=True) for (y, m), (d, c) in sorted(months.items())]
        else:
            for entry in items:
                number = f"{jnl.code}{entry.validation_number:06d}" if entry.validation_number else "Brouillard"
                lines = [Row("row", {"date": entry.entry_date, "reference": entry.reference or "", "number": number,
                                     "account": codes.get(line.account_id, ""),
                                     "label": line.label or entry.description or "",
                                     "debit_cents": line.debit_cents, "credit_cents": line.credit_cents}, carry=True)
                         for line in sorted(entry.lines, key=lambda line: line.id)]
                rows += lines
                rows.append(Row("group", {"label": f"Total écriture {entry.reference or number}", **_sums(lines)}))
        total = _sums([r for r in rows if r.carry])
        sections.append(Section(title=f"{jnl.code}   {jnl.label}", key=jnl.code, label=jnl.label, rows=rows,
                                footer=[Row("footer", {"label": f"Total journal {jnl.code}", **total})]))
    grand = {k: sum(s.footer[0].cells[k] for s in sections) for k in ("debit_cents", "credit_cents")}
    sections.append(Section(rows=[Row("total", {"label": "Total général", **grand})]))
    money = [Column("debit_cents", "Débit", MONEY, 27), Column("credit_cents", "Crédit", MONEY, 27)]
    if centralized:
        columns = [Column("label", "Mois")] + money
    else:
        columns = [Column("date", "Date", DATE, 16), Column("reference", "Pièce", CODE, 24),
                   Column("number", "N° écriture", CODE, 22), Column("account", "Compte", CODE, 20),
                   Column("label", "Libellé")] + money
    block = Block(columns, sections, carry="section", section_columns=("Journal", "Intitulé du journal"))
    title = "Journal centralisateur" if centralized else ("Journal" if journal else "Journaux")
    period = None if (start, end) == (fy.start_date, fy.end_date) else f"Du {start:%d/%m/%Y} au {end:%d/%m/%Y}"
    return _doc("journaux", title, fy, [block], suffix=(journal.code if journal else None), subtitle=period)


# ------------------------------------------------------------------ balance âgée des tiers (F5.2)

AGE_COLUMNS = (("not_due", "Non échu"), ("d30", "0 à 30 j"), ("d60", "31 à 60 j"), ("d90", "61 à 90 j"),
               ("older", "Plus de 90 j"))
AGE_KEYS = [k for k, _ in AGE_COLUMNS] + ["total"]
TIERS = (("411", "Clients", 1), ("401", "Fournisseurs", -1))   # sens du solde dû : débit pour les clients


def _bucket(due: date, as_of: date) -> str:
    late = (as_of - due).days
    if late < 0:
        return "not_due"
    return "d30" if late <= 30 else "d60" if late <= 60 else "d90" if late <= 90 else "older"


def _due_dates(entry_ids) -> dict[int, date]:
    """Échéance des factures (ventes, achats) comptabilisées par ces écritures."""
    from app.models import Purchase, Sale
    out = {}
    if not entry_ids:
        return out
    for model in (Sale, Purchase):
        for doc in model.query.filter(model.journal_entry_id.in_(entry_ids), model.due_date.isnot(None)):
            out[doc.journal_entry_id] = doc.due_date
    return out


def _origin(line: JournalLine) -> JournalLine:
    """Ligne d'origine d'une ligne reprise en à-nouveaux (ancienneté de la créance, pas de la reprise)."""
    seen = 0
    while line.carried_from_line_id and seen < 20:
        parent = db.session.get(JournalLine, line.carried_from_line_id)
        if parent is None:
            break
        line, seen = parent, seen + 1
    return line


def aged_balance(fy: FiscalYear, prev, params: dict, chart: str):
    """Solde non lettré des clients (411) et des fournisseurs (401) à une date (`as_of`, clôture par défaut),
    réparti par ancienneté de l'échéance (facture, sinon date de l'écriture d'origine) ; total par tiers."""
    as_of = _date_param(params, "as_of", fy.end_date, fy)
    letterings = {lt.id: lt for lt in Lettering.query.all()}
    entities = {e.id: e.name for e in Entity.query.all()}
    rows = (db.session.query(JournalLine, JournalEntry, Account)
            .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
            .join(Account, Account.id == JournalLine.account_id)
            .filter(JournalEntry.fiscal_year_id == fy.id, JournalEntry.entry_date <= as_of,
                    db.or_(Account.code.like("411%"), Account.code.like("401%"))).all())

    def is_open(line):
        lettering = letterings.get(line.lettering_id)
        return lettering is None or lettering.partial or (lettering.lettered_on or date.min) > as_of

    open_rows = [(line, entry, account) for line, entry, account in rows if is_open(line)]
    origins = {line.id: _origin(line) for line, _e, _a in open_rows}
    origin_entries = {o.entry_id for o in origins.values()}
    due = _due_dates(origin_entries)
    entry_dates = dict(db.session.query(JournalEntry.id, JournalEntry.entry_date)
                       .filter(JournalEntry.id.in_(origin_entries)).all()) if origin_entries else {}
    columns = [Column("code", "Compte", CODE, 24), Column("label", "Tiers")] + [
        Column(key, title, MONEY, 25) for key, title in AGE_COLUMNS] + [Column("total", "Solde dû", MONEY, 27)]
    blocks = []
    for prefix, title, sign in TIERS:
        tiers = defaultdict(lambda: dict.fromkeys(AGE_KEYS, 0))
        names = {}
        for line, entry, account in open_rows:
            if not account.code.startswith(prefix):
                continue
            # Compte collectif (411, 4110000…) : un tiers par fiche ; compte auxiliaire : le compte est le tiers.
            collective = account.code.rstrip("0") == prefix
            key = (account.code, line.entity_id if collective else None)
            names[key] = (entities.get(key[1]) if key[1] else None) or account.label
            origin = origins[line.id]
            due_on = due.get(origin.entry_id) or entry_dates.get(origin.entry_id) or entry.entry_date
            amount = sign * (line.debit_cents - line.credit_cents)
            tiers[key][_bucket(due_on, as_of)] += amount
            tiers[key]["total"] += amount
        lines = [Row("row", {"code": code, "label": names[(code, ent)], **sums}, carry=True)
                 for (code, ent), sums in sorted(tiers.items(), key=lambda kv: (kv[0][0], names[kv[0]]))
                 if any(sums.values())]
        total = {k: sum(r.cells[k] for r in lines) for k in AGE_KEYS}
        lines.append(Row("total", {"label": f"Total {title.lower()}", **total}))
        blocks.append(Block(columns, [Section(rows=lines)], title=title, carry="page"))
    return _doc("balance-agee", "Balance âgée des tiers", fy, blocks, orientation="landscape",
                subtitle=f"Solde non lettré au {as_of:%d/%m/%Y}, par ancienneté de l'échéance")


# ------------------------------------------------------------------ immobilisations (F5.3, F5.4)

def _registered(fy: FiscalYear) -> list[Asset]:
    """Fiches (composants plutôt que l'ensemble) présentes pendant l'exercice."""
    out = []
    for asset in Asset.query.all():
        if asset.components:
            continue
        out_on = asset.disposal_date if asset.status in ("sold", "scrapped") else None
        if asset.acquired_on > fy.end_date or (out_on and out_on < fy.start_date):
            continue
        out.append(asset)
    return out


def _by_account(assets) -> list[tuple[Account, list[Asset]]]:
    groups = defaultdict(list)
    for asset in assets:
        groups[asset.account_id].append(asset)
    accounts = {a.id: a for a in Account.query.filter(Account.id.in_(groups)).all()} if groups else {}
    return [(accounts[i], sorted(groups[i], key=lambda a: (a.acquired_on, a.id)))
            for i in sorted(groups, key=lambda i: accounts[i].code)]


def _rate(asset: Asset) -> str:
    if asset.method == "none" or not asset.duration_months:
        return ""
    from app.services.assets import default_coefficient
    rate = Decimal(1200) / asset.duration_months
    if asset.method == "regressive":
        rate *= Decimal(asset.fiscal_coefficient or default_coefficient(asset.duration_months))
    return f"{rate:.2f} %".replace(".", ",")


def _duration(asset: Asset) -> str:
    months = asset.duration_months
    if not months or asset.method == "none":
        return ""
    return f"{months // 12} ans" if months % 12 == 0 else f"{months} mois"


METHOD_SHORT = {"linear": "L", "regressive": "D", "none": "NA"}


def _year_figures(asset: Asset, fy: FiscalYear) -> tuple[int, int]:
    """(amortissements antérieurs, dotation de l'exercice) d'après le plan (`assets.schedule`)."""
    from app.services.assets import schedule
    rows = schedule(asset)
    before = [r for r in rows if r.stop < fy.start_date]
    prior = before[-1].cumulative_cents if before else (asset.prior_depreciation_cents or 0)
    current = next((r for r in rows if r.start <= fy.end_date and r.stop >= fy.start_date), None)
    return prior, (current.amount_cents if current else 0)


ASSET_MONEY = ("acquisition_cents", "prior_cents", "year_cents", "cumulative_cents", "net_cents")


def fixed_assets(fy: FiscalYear, prev, params: dict, chart: str):
    """Registre : bandeau par compte, une ligne par fiche, cumul du compte et total général ; cessions repérées."""
    sections, grand = [], dict.fromkeys(ASSET_MONEY, 0)
    for account, assets in _by_account(_registered(fy)):
        rows = []
        for asset in assets:
            prior, year = _year_figures(asset, fy)
            label = asset.label
            if asset.status in ("sold", "scrapped") and asset.disposal_date and asset.disposal_date <= fy.end_date:
                label += f" — {'cédée' if asset.status == 'sold' else 'mise au rebut'} le {asset.disposal_date:%d/%m/%Y}"
            rows.append(Row("row", {
                "number": str(asset.id), "label": label, "acquired_on": asset.acquired_on,
                "acquisition_cents": asset.acquisition_cents, "duration": _duration(asset), "rate": _rate(asset),
                "method": METHOD_SHORT.get(asset.method, asset.method), "prior_cents": prior, "year_cents": year,
                "cumulative_cents": prior + year, "net_cents": asset.acquisition_cents - prior - year}, carry=True))
        total = {k: sum(r.cells[k] for r in rows) for k in ASSET_MONEY}
        for k in ASSET_MONEY:
            grand[k] += total[k]
        sections.append(Section(title=f"{account.code}   {account.label}", key=account.code, label=account.label,
                                rows=rows, footer=[Row("footer", {"label": "Cumul du compte", **total})]))
    sections.append(Section(rows=[Row("total", {"label": "Total général", **grand})]))
    columns = [Column("number", "N°", CODE, 10), Column("label", "Désignation"),
               Column("acquired_on", "Acquis le", DATE, 16), Column("acquisition_cents", "Valeur d'origine", MONEY, 25),
               Column("duration", "Durée", TEXT, 14), Column("rate", "Taux", TEXT, 15), Column("method", "Mode", CODE, 10),
               Column("prior_cents", "Amort. antérieurs", MONEY, 25), Column("year_cents", "Dotation", MONEY, 23),
               Column("cumulative_cents", "Amort. cumulés", MONEY, 25), Column("net_cents", "Valeur nette", MONEY, 25)]
    blocks = [Block(columns, sections, carry="section", section_columns=("Compte", "Intitulé du compte"))]
    subtitle = None
    gaps = _ledger_gaps(fy)
    if gaps:
        blocks.append(gaps)
        count = len(gaps.sections[0].rows) - 1
        subtitle = (f"Le registre diffère de la comptabilité sur {count} compte{'s' if count > 1 else ''} : "
                    "voir le rapprochement en fin d'édition")
    return _doc("immobilisations", "Liste des immobilisations", fy, blocks, orientation="landscape", subtitle=subtitle)


def _ledger_gaps(fy: FiscalYear) -> Block | None:
    """Comptes 20, 21, 22, 24 dont le brut du grand livre diffère du registre (`assets.ledger_gaps`)."""
    from app.services.assets import ledger_gaps
    gaps = ledger_gaps(fy)
    if not gaps:
        return None
    rows = [Row("row", {"code": g["account"]["code"], "label": g["account"]["label"], "register_cents": g["register_cents"],
                        "ledger_cents": g["ledger_cents"], "gap_cents": g["gap_cents"]}) for g in gaps]
    rows.append(Row("total", {"label": "Total", **{k: sum(r.cells[k] for r in rows)
                                                   for k in ("register_cents", "ledger_cents", "gap_cents")}}))
    columns = [Column("code", "Compte", CODE, 20), Column("label", "Intitulé"),
               Column("register_cents", "Registre (brut)", MONEY, 30), Column("ledger_cents", "Comptabilité (brut)", MONEY, 30),
               Column("gap_cents", "Écart", MONEY, 30)]
    return Block(columns, [Section(rows=rows)], title="Rapprochement avec la comptabilité")


SIMULATION_YEARS = 6


def _horizon(fy: FiscalYear):
    """L'exercice et les suivants (`SIMULATION_YEARS` en tout) : périodes, clés de colonnes, libellés."""
    from app.services.assets import periods
    until = date(fy.start_date.year + SIMULATION_YEARS + 1, fy.start_date.month, 1) - timedelta(days=1)
    horizon = periods(fy.start_date, until)[:SIMULATION_YEARS]
    labels = [f.label if f is not None else (str(s.year) if (s.month, s.day) == (1, 1) else f"{s.year}-{e.year}")
              for s, e, f in horizon]
    return horizon, [f"y{i}" for i in range(len(horizon))], labels


def depreciation_plan(fy: FiscalYear, prev, params: dict, chart: str):
    """Dotations prévues de l'exercice et des cinq suivants, par fiche et par compte (plan `assets.schedule`)."""
    from app.services.assets import schedule
    horizon, keys, labels = _horizon(fy)
    money = ["net_start_cents"] + keys
    sections, grand = [], dict.fromkeys(money, 0)
    for account, assets in _by_account([a for a in _registered(fy) if a.method != "none"]):
        rows = []
        for asset in assets:
            prior, _year = _year_figures(asset, fy)
            cells = {"label": asset.label, "net_start_cents": asset.acquisition_cents - prior, **dict.fromkeys(keys, 0)}
            for row in schedule(asset):
                for key, (p_start, p_end, _f) in zip(keys, horizon):
                    if p_start <= row.start <= p_end:
                        cells[key] += row.amount_cents
            rows.append(Row("row", cells, carry=True))
        total = {k: sum(r.cells[k] for r in rows) for k in money}
        for k in money:
            grand[k] += total[k]
        sections.append(Section(title=f"{account.code}   {account.label}", key=account.code, label=account.label,
                                rows=rows, footer=[Row("footer", {"label": "Cumul du compte", **total})]))
    sections.append(Section(rows=[Row("total", {"label": "Total général", **grand})]))
    columns = ([Column("label", "Désignation"), Column("net_start_cents", "VNC à l'ouverture", MONEY, 26)]
               + [Column(k, label, MONEY, 24) for k, label in zip(keys, labels)])
    block = Block(columns, sections, carry="section", section_columns=("Compte", "Intitulé du compte"))
    return _doc("amortissements", "Simulation des amortissements", fy, [block], orientation="landscape",
                subtitle=f"Dotations prévues sur {len(horizon)} exercices, d'après le plan d'amortissement")


# ------------------------------------------------------------------ échéancier des emprunts (F7b)

SHORT_TERM_DAYS = 366


def loans_in(fy: FiscalYear) -> list:
    """Emprunts débloqués au plus tard à la clôture et non soldés à l'ouverture."""
    from app.models import Loan
    out = []
    for loan in Loan.query.order_by(Loan.start_date, Loan.id):
        last = loan.installments[-1].due_date if loan.installments else loan.start_date
        if loan.start_date <= fy.end_date and last >= fy.start_date:
            out.append(loan)
    return out


def is_short_term(loan) -> bool:
    """Court terme : durée initiale d'un an au plus (déblocage → dernière échéance)."""
    last = loan.installments[-1].due_date if loan.installments else loan.start_date
    return (last - loan.start_date).days <= SHORT_TERM_DAYS


def loan_schedule(fy: FiscalYear, prev, params: dict, chart: str):
    """Échéancier pluriannuel : capital remboursé, intérêts et assurance de l'exercice et des cinq suivants, par
    emprunt (moyen et long terme, puis court terme) ; annuités totales ; rapprochement avec la comptabilité."""
    from app.services import loans as loans_service
    horizon, keys, labels = _horizon(fy)
    after = horizon[-1][1] if horizon else fy.end_date
    groups = {"long": [], "short": []}
    for loan in loans_in(fy):
        begin = (loan.principal_cents if loan.start_date >= fy.start_date
                 else loans_service.remaining_at(loan, fy.start_date - timedelta(days=1)))
        cells = {k: dict.fromkeys(keys, 0) for k in ("capital", "interest", "insurance")}
        for inst in loan.installments:
            for key, (p_start, p_end, _f) in zip(keys, horizon):
                if p_start <= inst.due_date <= p_end:
                    cells["capital"][key] += inst.principal_cents
                    cells["interest"][key] += inst.interest_cents
                    cells["insurance"][key] += inst.insurance_cents
        label = " — ".join(x for x in (loan.label, loan.lender) if x)
        end = loan.installments[-1].due_date if loan.installments else None
        groups["short" if is_short_term(loan) else "long"].append((loan, {
            "capital": {"label": label, "principal_cents": loan.principal_cents,
                        "rate": f"{loan.rate_percent:.2f} %".replace(".", ","), "end": end, "begin_cents": begin,
                        **cells["capital"], "rest_cents": loans_service.remaining_at(loan, after)},
            "interest": {"label": label, **cells["interest"]},
            "insurance": {"label": label, **cells["insurance"]}}))

    sections, capital_total = [], dict.fromkeys(["principal_cents", "begin_cents", *keys, "rest_cents"], 0)
    for group, heading, short in (("long", "Emprunts à moyen et long terme", "Total moyen et long terme"),
                                  ("short", "Emprunts à court terme", "Total court terme")):
        if not groups[group]:
            continue
        rows = [Row("row", cells["capital"], carry=True) for _loan, cells in groups[group]]
        total = {k: sum(r.cells[k] for r in rows) for k in capital_total}
        for k in capital_total:
            capital_total[k] += total[k]
        sections.append(Section(title=heading, key=group, label=heading, rows=rows,
                                footer=[Row("footer", {"label": short, **total})]))
    sections.append(Section(rows=[Row("total", {"label": "Total", **capital_total})]))
    years = [Column(k, label, MONEY, 22) for k, label in zip(keys, labels)]
    blocks = [Block([Column("label", "Emprunt"), Column("principal_cents", "Capital initial", MONEY, 23),
                     Column("rate", "Taux", TEXT, 14, align_right=True), Column("end", "Fin", DATE, 16),
                     Column("begin_cents", "Dû au début", MONEY, 23), *years,
                     Column("rest_cents", "Dû ensuite", MONEY, 23)],
                    sections, title="Capital remboursé", carry="section")]

    # Intérêts, assurance et annuités : mêmes colonnes (exercices), un seul tableau (une page de moins chacun).
    items = groups["long"] + groups["short"]
    charges, totals = [], {}
    for kind, heading in (("interest", "Intérêts"), ("insurance", "Assurance")):
        rows = [Row("row", cells[kind], carry=True) for _loan, cells in items
                if kind == "interest" or any(cells[kind][k] for k in keys)]
        totals[kind] = {k: sum(r.cells[k] for r in rows) for k in keys}
        if kind == "insurance" and not any(totals[kind].values()):
            continue
        charges.append(Section(title=heading, key=kind, label=heading, rows=rows,
                               footer=[Row("footer", {"label": f"Total {heading.lower()}", **totals[kind]})]))
    summary = [Row("row", {"label": "Capital", **{k: capital_total[k] for k in keys}}),
               Row("row", {"label": "Intérêts", **totals["interest"]})]
    if any(totals["insurance"].values()):
        summary.append(Row("row", {"label": "Assurance", **totals["insurance"]}))
    summary.append(Row("total", {"label": "Annuités", **{k: sum(r.cells[k] for r in summary) for k in keys}}))
    charges.append(Section(title="Annuités totales", key="annuities", label="Annuités totales", rows=summary))
    blocks.append(Block([Column("label", "Emprunt"), *years], charges, title="Intérêts, assurance et annuités",
                        carry="section"))
    subtitle = f"Remboursements prévus sur {len(horizon)} exercices, d'après les tableaux d'amortissement"
    gaps = [r for r in loans_service.reconciliation(fy)["capital"] if r["gap_cents"]] if groups["long"] or groups["short"] else []
    if gaps:
        rows = [Row("row", {"code": g["account"]["code"], "label": g["account"]["label"], "schedule_cents": g["schedule_cents"],
                            "ledger_cents": g["ledger_cents"], "gap_cents": g["gap_cents"]}) for g in gaps]
        blocks.append(Block([Column("code", "Compte", CODE, 20), Column("label", "Intitulé"),
                             Column("schedule_cents", "Tableaux (restant dû)", MONEY, 32),
                             Column("ledger_cents", "Comptabilité", MONEY, 30), Column("gap_cents", "Écart", MONEY, 30)],
                            [Section(rows=rows)], title=f"Rapprochement au {fy.end_date:%d/%m/%Y}"))
        subtitle += f" ; capital restant dû différent de la comptabilité sur {len(gaps)} compte{'s' if len(gaps) > 1 else ''}"
    return _doc("echeancier", "Échéancier des emprunts", fy, blocks, orientation="landscape", subtitle=subtitle)


# ------------------------------------------------------------------ stocks (F5.5)

STOCK_MONEY = ("value_cents", "depreciation_cents", "net_cents")


def stocks(fy: FiscalYear, prev, params: dict, chart: str):
    """Inventaire de clôture par famille : désignation, quantité, unité, prix unitaire, valeur ; cumul et total."""
    from app.services import stock_inventory
    if not stock_inventory.enabled():
        raise EditionError("Le détail des stocks est réservé aux exploitations agricoles qui tiennent un inventaire.")
    data = stock_inventory.overview(fy)
    labels = {c["key"]: c["label"] for c in stock_inventory.categories()}
    order = [c["key"] for c in stock_inventory.categories()]
    families = defaultdict(list)
    for item in data["items"]:
        families[item["category"]].append(item)
    sections, grand = [], dict.fromkeys(STOCK_MONEY, 0)
    for key in sorted(families, key=lambda k: order.index(k) if k in order else len(order)):
        rows = []
        for item in families[key]:
            value, dep = item["value_cents"] or 0, item["depreciation_cents"] or 0
            rows.append(Row("row", {"account": item["account"]["code"], "label": item["label"],
                                    "quantity": Decimal(item["quantity"]), "unit": item["unit"],
                                    "unit_value_cents": item["unit_value_cents"], "value_cents": value,
                                    "depreciation_cents": dep, "net_cents": value - dep}, carry=True))
        total = {k: sum(r.cells[k] for r in rows) for k in STOCK_MONEY}
        for k in STOCK_MONEY:
            grand[k] += total[k]
        sections.append(Section(title=labels.get(key, key), key=key, label=labels.get(key, key), rows=rows,
                                footer=[Row("footer", {"label": "Cumul de la famille", **total})]))
    sections.append(Section(rows=[Row("total", {"label": "Total des stocks", **grand})]))
    columns = [Column("account", "Compte", CODE, 18), Column("label", "Désignation"),
               Column("quantity", "Quantité", QUANTITY, 20), Column("unit", "Unité", CODE, 13),
               Column("unit_value_cents", "Prix unitaire", MONEY, 22, total=False),
               Column("value_cents", "Valeur", MONEY, 24), Column("depreciation_cents", "Dépréciation", MONEY, 22),
               Column("net_cents", "Valeur nette", MONEY, 24)]
    block = Block(columns, sections, carry="section", section_columns=("Famille", "Intitulé de la famille"))
    return _doc("stocks", "Détail des stocks", fy, [block], orientation="landscape",
                subtitle=f"Inventaire au {fy.end_date:%d/%m/%Y}")


# ------------------------------------------------------------------ compte de résultat détaillé (F6.5)

def detailed_income(fy: FiscalYear, prev, params: dict, chart: str):
    """Produits puis charges, par rubrique (comptes à deux chiffres), puis compte par compte : N, N-1, variation ;
    total des produits, des charges et résultat. Même source que la Balance (`app.services.balance`)."""
    from app.services import balance as balance_service

    from .editions import percent

    def nets(year):
        if year is None:
            return {}, {}
        lines = [l for l in balance_service.build(year.id, "code", False, set()).lines if l.kind == "account"]
        return ({l.code: l.sums.debit_cents - l.sums.credit_cents for l in lines}, {l.code: l.label for l in lines})

    cur, cur_labels = nets(fy)
    old, old_labels = nets(prev)
    labels = {**old_labels, **cur_labels}
    heads = {a.code: a.label for a in Account.query.filter(db.func.length(Account.code) == 2)}

    def cells(n, p):
        var = n - p if prev is not None else None
        return {"n": n, "p": p if prev is not None else None, "var": var, "var_pct": percent(var, p)}

    sections, totals = [], {}
    for side, cls, sign in (("Produits", "7", -1), ("Charges", "6", 1)):
        codes = sorted(c for c in set(cur) | set(old) if c.startswith(cls) and (cur.get(c) or old.get(c)))
        groups = defaultdict(list)
        for code in codes:
            groups[code[:2]].append(code)
        side_n = side_p = 0
        for head in sorted(groups):
            rows = []
            for code in groups[head]:
                n, p = sign * cur.get(code, 0), sign * old.get(code, 0)
                rows.append(Row("row", {"code": code, "label": labels.get(code, ""), **cells(n, p)}, carry=True))
            n = sum(r.cells["n"] for r in rows)
            p = sum(r.cells["p"] or 0 for r in rows)
            side_n, side_p = side_n + n, side_p + p
            name = heads.get(head) or f"Comptes {head}"
            sections.append(Section(title=f"{head}   {name}", key=head, label=name, rows=rows,
                                    footer=[Row("footer", {"label": f"Total {head} — {name}",
                                                           **cells(n, p)})]))
        totals[side] = (side_n, side_p)
        sections.append(Section(rows=[Row("total", {"label": f"Total des {side.lower()}", **cells(side_n, side_p)})]))
    result = (totals["Produits"][0] - totals["Charges"][0], totals["Produits"][1] - totals["Charges"][1])
    word = "Bénéfice" if result[0] >= 0 else "Perte"
    sections.append(Section(rows=[Row("result", {"label": f"Résultat de l'exercice ({word.lower()})", **cells(*result)})]))
    columns = [Column("code", "Compte", CODE, 22), Column("label", "Intitulé"), Column("n", fy.label, MONEY, 27)]
    if prev is not None:
        columns += [Column("p", prev.label, MONEY, 27), Column("var", "Variation", MONEY, 25),
                    Column("var_pct", "Var. %", TEXT, 19, align_right=True)]
    block = Block(columns, sections, carry="section", section_columns=("Rubrique", "Intitulé de la rubrique"))
    return _doc("compte-de-resultat-detaille", "Compte de résultat détaillé", fy, [block])


BUILDERS = {"compte-de-resultat-detaille": detailed_income, "journaux": journals, "balance-agee": aged_balance, "immobilisations": fixed_assets,
            "amortissements": depreciation_plan, "echeancier": loan_schedule, "stocks": stocks}
