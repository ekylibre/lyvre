"""Édition « Export FEC » (lot C, F4 de claudedocs/besoins_editions_comptables_exports.md).

À tout moment, sans rien valider : le FEC est produit par l'essai à blanc de `app.services.fec` (numérotation
provisoire des brouillards, annulée par un point de sauvegarde). Exercice clôturé définitivement : le fichier
figé à la clôture (empreinte vérifiée), inchangé. La vue tableur (XLSX, ODS, CSV) relit le fichier produit :
mêmes lignes, mêmes 18 colonnes, montants et dates typés ; elle sert au contrôle et n'est pas déposable.
"""
from dataclasses import dataclass, field
from datetime import date, datetime

from app.extensions import db
from app.models import FiscalYear, JournalEntry
from app.models.fiscal_year import FY_OPEN
from app.services import fec

from .model import CODE, DATE, DEFINITIVE, MONEY, PROVISIONAL, TEXT, Block, Column, ReportDoc, Row, Section

SCOPES = ("all", "validated")       # validées et brouillards (défaut) | validées seulement
DATE_FIELDS = frozenset({"EcritureDate", "PieceDate", "DateLet", "ValidDate"})
MONEY_FIELDS = frozenset({"Debit", "Credit", "Montantdevise"})
CODE_FIELDS = frozenset({"JournalCode", "EcritureNum", "CompteNum", "CompAuxNum", "PieceRef", "EcritureLet",
                         "Idevise"})


class FecUnavailable(Exception):
    """FEC impossible à produire (SIREN manquant, écriture déséquilibrée…) ou fichier figé illisible."""

    def __init__(self, errors: list[str], warnings: list[str] | None = None):
        super().__init__(" ".join(errors))
        self.errors = errors
        self.warnings = warnings or []


@dataclass
class FecEdition:
    content: bytes
    filename: str
    scope: str
    provisional: bool
    frozen: bool
    sha256: str
    lines: int
    entries: int
    drafts: int                      # brouillards inclus (numérotés provisoirement)
    total_debit_cents: int
    total_credit_cents: int
    warnings: list = field(default_factory=list)
    problems: list = field(default_factory=list)   # anomalies de la relecture (`fec.verify`)


def parse_scope(value: str | None) -> str:
    if value in (None, ""):
        return "all"
    if value not in SCOPES:
        raise ValueError("Choix inconnu : « all » (validées et brouillards) ou « validated » (validées seulement).")
    return value


def _drafts(fy: FiscalYear) -> int:
    return db.session.query(JournalEntry.id).filter(JournalEntry.fiscal_year_id == fy.id,
                                                    JournalEntry.validation_number.is_(None)).count()


def produce(fy: FiscalYear, scope: str = "all") -> FecEdition:
    """FEC de l'édition. Aucune écriture n'est validée ni numérotée en base (F4.3)."""
    if fy.is_final and fy.fec_path:
        from app.views.fec import FecUnavailable as FrozenUnavailable, fec_content
        try:
            content, name = fec_content(fy)
        except FrozenUnavailable as exc:
            raise FecUnavailable([str(exc)]) from None
        rows = parse(content)
        return FecEdition(content=content, filename=name, scope=scope, provisional=False, frozen=True,
                          sha256=fy.fec_sha256, lines=len(rows),
                          entries=len({(r["JournalCode"], r["EcritureNum"]) for r in rows}), drafts=0,
                          total_debit_cents=sum(r["Debit"] for r in rows),
                          total_credit_cents=sum(r["Credit"] for r in rows), problems=fec.verify(content))
    drafts = 0 if scope == "validated" else _drafts(fy)
    fec_file, errors, warnings, problems = fec.preview(fy, validated_only=scope == "validated")
    if errors:
        raise FecUnavailable(errors, warnings)
    provisional = fy.status == FY_OPEN or drafts > 0
    name = fec_file.filename.replace(".txt", "_provisoire.txt") if provisional else fec_file.filename
    return FecEdition(content=fec_file.content, filename=name, scope=scope, provisional=provisional, frozen=False,
                      sha256=fec_file.sha256, lines=fec_file.lines, entries=fec_file.entries, drafts=drafts,
                      total_debit_cents=fec_file.total_debit_cents, total_credit_cents=fec_file.total_credit_cents,
                      warnings=warnings, problems=problems)


# ------------------------------------------------------------------ vue tableur

def _cents(text: str) -> int | None:
    if not text:
        return None
    units, _, dec = text.lstrip("-").partition(",")
    return (-1 if text.startswith("-") else 1) * (int(units or 0) * 100 + int((dec or "0").ljust(2, "0")[:2]))


def _date(text: str) -> date | None:
    return datetime.strptime(text, "%Y%m%d").date() if text else None


def parse(content: bytes) -> list[dict]:
    """Lignes du fichier, champs typés : montants en centimes, dates en `date`, le reste en texte."""
    text = content.decode(fec.ENCODING)
    rows = [r for r in text.split("\r\n") if r][1:]
    out = []
    for row in rows:
        values = dict(zip(fec.FIELDS, row.split(fec.SEPARATOR)))
        for key in fec.FIELDS:
            raw = values.get(key, "")
            values[key] = _date(raw) if key in DATE_FIELDS else _cents(raw) if key in MONEY_FIELDS else raw
        values["Debit"] = values["Debit"] or 0
        values["Credit"] = values["Credit"] or 0
        out.append(values)
    return out


def _kind(name: str) -> str:
    return DATE if name in DATE_FIELDS else MONEY if name in MONEY_FIELDS else CODE if name in CODE_FIELDS else TEXT


def tabular_doc(fy: FiscalYear, edition: FecEdition) -> ReportDoc:
    """Les lignes du FEC, sous la forme commune aux éditions (rendus de `render_tabular`)."""
    from .editions import _organization

    columns = [Column(name, name, _kind(name)) for name in fec.FIELDS]
    rows = [Row("row", values) for values in parse(edition.content)]
    scope = "écritures validées seules" if edition.scope == "validated" else "écritures validées et brouillards"
    subtitle = ("FEC figé à la clôture" if edition.frozen else scope) + " — vue de contrôle, non déposable"
    return ReportDoc(edition="fec", title="Export FEC", status=PROVISIONAL if edition.provisional else DEFINITIVE,
                     organization=_organization(), period=(fy.start_date, fy.end_date), fiscal_year=fy.label,
                     blocks=[Block(columns, [Section(rows=rows)], title="FEC", kind_column=False)],
                     orientation="landscape", filename=edition.filename.removesuffix(".txt"), subtitle=subtitle)
