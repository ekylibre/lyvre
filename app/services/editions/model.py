"""Modèle neutre d'une édition comptable (lot B, claudedocs/design_editions_exports.md § 3).

Les constructeurs (`editions.py`) produisent un `ReportDoc` ; les rendus (PDF, XLSX, ODS, CSV) le lisent sans
connaître l'édition. Montants en centimes (entiers), dates en `date`.
"""
from dataclasses import dataclass, field
from datetime import date, datetime

TEXT, CODE, DATE, MONEY, BALANCE, QUANTITY = "text", "code", "date", "money", "balance", "quantity"
DEFINITIVE, PROVISIONAL = "DÉFINITIF", "PROVISOIRE"

# Libellés de la colonne « Type » du CSV.
KIND_LABELS = {
    "row": "ligne", "section": "section", "subhead": "sous-titre", "group": "sous-total", "class": "sous-total",
    "total": "total", "result": "résultat", "band": "bandeau", "footer": "pied", "carry": "report",
}
STRONG = frozenset({"section", "subhead", "group", "class", "total", "result", "band", "footer", "carry"})


@dataclass(frozen=True)
class Column:
    key: str
    title: str
    kind: str = TEXT          # text | code | date | money | balance (signé, affiché avec D / C) | quantity (Decimal)
    width: float = 0          # mm dans le PDF ; 0 = partage du reste
    total: bool = True        # montant cumulé dans les reports (non : prix unitaire)
    align_right: bool = False  # texte aligné à droite (pourcentages)

    @property
    def numeric(self) -> bool:
        return self.kind in (MONEY, BALANCE)

    @property
    def right(self) -> bool:
        return self.align_right or self.kind in (MONEY, BALANCE, QUANTITY)


@dataclass
class Row:
    kind: str                 # row | section | subhead | group | class | total | result | band | footer | carry
    cells: dict
    indent: int = 0
    carry: bool = False       # ligne de détail qui entre dans les reports de page


@dataclass
class Section:
    title: str | None = None  # bandeau (grand livre), répété en haut de page si la section est coupée
    key: str | None = None
    label: str | None = None
    rows: list[Row] = field(default_factory=list)
    footer: list[Row] = field(default_factory=list)


@dataclass
class Block:
    columns: list[Column]
    sections: list[Section]
    title: str | None = None
    carry: str = "none"       # none | page | section
    section_columns: tuple = ()  # (titre code, titre libellé) ajoutés aux tableurs pour situer la section
    kind_column: bool = True     # colonne « Type » du CSV (non : FEC, colonnes réglementaires seules)

    def money_keys(self) -> list[str]:
        return [c.key for c in self.columns if c.numeric and c.total]


@dataclass
class ReportDoc:
    edition: str
    title: str
    status: str
    organization: dict
    period: tuple[date, date]
    fiscal_year: str
    blocks: list[Block]
    orientation: str = "portrait"
    filename: str = "edition"
    subtitle: str | None = None
    generated_at: datetime = field(default_factory=datetime.now)
    whole_euros: bool = False    # montants arrondis à l'euro (états de la plaquette, F6.7)
