"""Rendus tableur des éditions : XLSX (openpyxl), ODS (odfpy), CSV (claudedocs/design_editions_exports.md § 5.2).

Les trois formats lisent la même table à plat (`flatten`) : montants en euros (nombres), dates typées, libellés
entiers (le PDF les coupe, pas le tableur). Le solde progressif du grand livre est signé (débit positif).
"""
import csv
import re
from dataclasses import dataclass
from io import BytesIO, StringIO

from .model import BALANCE, DATE, KIND_LABELS, MONEY, QUANTITY, STRONG, Block, ReportDoc

FILLS = {"band": "D9DBDA", "footer": "DBE8F5", "carry": "DBE8F5", "section": "EEF1EF", "group": "F2F4F3",
         "class": "E9EDEB", "total": "E9EDEB", "result": "D9DBDA", "header": "E4ECF4"}
RULED = frozenset({"total", "result", "class"})


@dataclass
class FlatRow:
    kind: str
    values: list          # dans l'ordre des en-têtes ; montants en euros (float), dates, textes ou None


def headers(block: Block) -> list[str]:
    titles = list(block.section_columns)
    for column in block.columns:
        title = column.title or "Libellé"
        titles.append(f"{title} (débit +)" if column.kind == BALANCE else title)
    return titles


def kinds(block: Block) -> list[str]:
    return ["code", "text"][:len(block.section_columns)] + [c.kind for c in block.columns]


def _value(row, column):
    value = row.cells.get(column.key)
    if column.numeric:
        return None if value is None else value / 100
    if column.kind == QUANTITY:
        return None if value is None else float(value)
    return value


def flatten(block: Block) -> list[FlatRow]:
    """Lignes à plat : colonnes de section (compte, intitulé) répétées sur chaque ligne, pour filtrer."""
    label_index = next((i for i, c in enumerate(block.columns) if c.key == "label"), 0)
    out = []
    for section in block.sections:
        prefix = [section.key, section.label] if block.section_columns else []
        if section.title and block.section_columns:
            out.append(FlatRow("band", prefix + [None] * len(block.columns)))
        for row in list(section.rows) + list(section.footer):
            values = [_value(row, c) for c in block.columns]
            if row.kind in ("footer", "carry"):
                values[label_index] = row.cells.get("label")
            elif row.indent and isinstance(values[label_index], str):
                values[label_index] = "    " * row.indent + values[label_index]
            out.append(FlatRow(row.kind, prefix + values))
    return out


def preamble(doc: ReportDoc) -> list[str]:
    org = doc.organization
    return [
        org["name"] + (f" — SIREN {org['siren']}" if org.get("siren") else ""),
        f"{doc.title} — exercice {doc.fiscal_year} : du {doc.period[0]:%d/%m/%Y} au {doc.period[1]:%d/%m/%Y}",
        f"{doc.status} — édité le {doc.generated_at:%d/%m/%Y à %H:%M}" + (f" — {doc.subtitle}" if doc.subtitle else ""),
    ]


def _sheet_title(block: Block, doc: ReportDoc) -> str:
    """Nom de feuille : 31 caractères, sans les caractères interdits par Excel (« Rapprochement au 31/12/2025 »)."""
    return re.sub(r"[\\/*?:\[\]]", "-", block.title or doc.title)[:31]


def _numeric(kind: str) -> bool:
    return kind in (MONEY, BALANCE)


# ------------------------------------------------------------------ CSV

def render_csv(doc: ReportDoc) -> bytes:
    """UTF-8 avec BOM, `;`, virgule décimale, colonne Type, sans préambule. Plusieurs blocs (bilan) : à la suite,
    chacun avec ses en-têtes, et une colonne Bloc."""
    buf = StringIO()
    writer = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    several = len(doc.blocks) > 1
    for index, block in enumerate(doc.blocks):
        if index:
            writer.writerow([])
        lead = ["Type"] if block.kind_column else []
        writer.writerow(lead + (["Bloc"] if several else []) + headers(block))
        for flat in flatten(block):
            cells = []
            for kind, value in zip(kinds(block), flat.values):
                if value is None:
                    cells.append("")
                elif _numeric(kind):
                    cells.append(f"{value:.2f}".replace(".", ","))
                elif kind == DATE:
                    cells.append(value.strftime("%d/%m/%Y"))
                elif kind == QUANTITY:
                    cells.append(f"{value:.3f}".rstrip("0").rstrip(".").replace(".", ","))
                else:
                    cells.append(str(value))
            kind = [KIND_LABELS.get(flat.kind, flat.kind)] if block.kind_column else []
            writer.writerow(kind + ([block.title or ""] if several else []) + cells)
    return ("﻿" + buf.getvalue()).encode("utf-8")


# ------------------------------------------------------------------ XLSX

EURO_FORMAT = '#,##0.00 "€";-#,##0.00 "€";""'


def render_xlsx(doc: ReportDoc) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    lines = preamble(doc)
    for block in doc.blocks:
        ws = wb.create_sheet(_sheet_title(block, doc))
        for i, line in enumerate(lines, start=1):
            ws.cell(row=i, column=1, value=line).font = Font(bold=i == 1, size=12 if i == 1 else 10)
        header_row = len(lines) + 2
        titles = headers(block)
        for col, title in enumerate(titles, start=1):
            c = ws.cell(row=header_row, column=col, value=title)
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor=FILLS["header"])
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        column_kinds = kinds(block)
        widths = [len(t) for t in titles]
        for r, flat in enumerate(flatten(block), start=header_row + 1):
            fill = PatternFill("solid", fgColor=FILLS[flat.kind]) if flat.kind in FILLS else None
            for col, (kind, value) in enumerate(zip(column_kinds, flat.values), start=1):
                c = ws.cell(row=r, column=col, value=value)
                if _numeric(kind):
                    c.number_format = EURO_FORMAT
                elif kind == DATE:
                    c.number_format = "DD/MM/YYYY"
                elif kind == QUANTITY:
                    c.number_format = "#,##0.###"
                if flat.kind in STRONG:
                    c.font = Font(bold=True)
                if fill:
                    c.fill = fill
                if flat.kind in RULED:
                    c.border = Border(top=Side(style="thin", color="8A8F8C"))
                size = 14 if _numeric(kind) else 10 if kind == DATE else len(str(value or ""))
                widths[col - 1] = max(widths[col - 1], size)
        for col, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(col)].width = min(max(width + 2, 6), 60)
        ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
        ws.print_title_rows = f"{header_row}:{header_row}"
        ws.page_setup.orientation = doc.orientation
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ------------------------------------------------------------------ ODS

def render_ods(doc: ReportDoc) -> bytes:
    from odf.number import DateStyle, Day, Month, Number, NumberStyle, Text as NumberText, Year
    from odf.opendocument import OpenDocumentSpreadsheet
    from odf.style import Style, TableCellProperties, TableColumnProperties, TextProperties
    from odf.table import Table, TableCell, TableColumn, TableRow
    from odf.text import P

    ods = OpenDocumentSpreadsheet()
    euro = NumberStyle(name="nEuro")
    euro.addElement(Number(decimalplaces="2", minintegerdigits="1", grouping="true"))
    euro.addElement(NumberText(text=" €"))
    ods.automaticstyles.addElement(euro)
    day = DateStyle(name="nDate")
    for element in (Day(style="long"), NumberText(text="/"), Month(style="long"), NumberText(text="/"),
                    Year(style="long")):
        day.addElement(element)
    ods.automaticstyles.addElement(day)
    widths = {}
    for kind, width in (("text", "7cm"), ("other", "2.8cm")):
        col = Style(name=f"w{kind}", family="table-column")
        col.addElement(TableColumnProperties(columnwidth=width))
        ods.automaticstyles.addElement(col)
        widths[kind] = col
    cache = {}

    def style(row_kind: str, data: str) -> Style:
        """Style de cellule : nature de la ligne (gras, fond) × nature de la donnée (euros, date, texte)."""
        key = (row_kind, data)
        if key not in cache:
            attrs = {"name": f"c{len(cache)}", "family": "table-cell"}
            if data == MONEY:
                attrs["datastylename"] = "nEuro"
            elif data == DATE:
                attrs["datastylename"] = "nDate"
            s = Style(**attrs)
            if row_kind in FILLS:
                s.addElement(TableCellProperties(backgroundcolor=f"#{FILLS[row_kind].lower()}"))
            if row_kind in STRONG or row_kind in ("header", "title"):
                s.addElement(TextProperties(fontweight="bold"))
            ods.automaticstyles.addElement(s)
            cache[key] = s
        return cache[key]

    def text_cell(text, row_kind="row"):
        cell = TableCell(valuetype="string", stylename=style(row_kind, "text"))
        cell.addElement(P(text="" if text is None else str(text)))
        return cell

    lines = preamble(doc)
    for block in doc.blocks:
        table = Table(name=_sheet_title(block, doc))
        column_kinds = kinds(block)
        for kind in column_kinds:
            table.addElement(TableColumn(stylename=widths["text" if kind == "text" else "other"]))
        for i, line in enumerate(lines):
            tr = TableRow()
            tr.addElement(text_cell(line, "title" if i == 0 else "row"))
            table.addElement(tr)
        table.addElement(TableRow())
        tr = TableRow()
        for title in headers(block):
            tr.addElement(text_cell(title, "header"))
        table.addElement(tr)
        for flat in flatten(block):
            tr = TableRow()
            for kind, value in zip(column_kinds, flat.values):
                if value is None:
                    cell = TableCell(stylename=style(flat.kind, "text"))
                elif _numeric(kind):
                    cell = TableCell(valuetype="float", value=f"{value:.2f}", stylename=style(flat.kind, MONEY))
                    cell.addElement(P(text=f"{value:,.2f} €".replace(",", " ").replace(".", ",")))
                elif kind == QUANTITY:
                    cell = TableCell(valuetype="float", value=f"{value:g}", stylename=style(flat.kind, "text"))
                    cell.addElement(P(text=f"{value:g}".replace(".", ",")))
                elif kind == DATE:
                    cell = TableCell(valuetype="date", datevalue=value.isoformat(), stylename=style(flat.kind, DATE))
                    cell.addElement(P(text=value.strftime("%d/%m/%Y")))
                else:
                    cell = text_cell(value, flat.kind)
                tr.addElement(cell)
            table.addElement(tr)
        ods.spreadsheet.addElement(table)
    buf = BytesIO()
    ods.write(buf)
    return buf.getvalue()


RENDERERS = {"csv": render_csv, "xlsx": render_xlsx, "ods": render_ods}
MIMETYPES = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ods": "application/vnd.oasis.opendocument.spreadsheet",
    "csv": "text/csv; charset=utf-8",
}
