"""Rendu PDF des éditions (WeasyPrint) : pages déjà découpées par `paginate`, en-tête et pied par `@page`
(claudedocs/design_editions_exports.md § 5.1)."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from flask import render_template

from app.services import branding

from .model import BALANCE, DATE, MONEY, QUANTITY, STRONG, ReportDoc
from .paginate import paginate

ROW_MM = 4.2                       # hauteur d'une ligne (unité de pagination), gabarit editions/document.html
PAGE_MM = {"portrait": (210, 297), "landscape": (297, 210)}
MARGIN_TOP_MM, MARGIN_BOTTOM_MM, MARGIN_SIDE_MM = 34, 14, 10
HEAD_MM, TITLE_MM = 9, 7           # en-têtes de colonnes, titre du bloc
CHUNK_PAGES = 12                   # au-delà, rendu par paquets de pages dans des processus séparés
MAX_WORKERS = 4


def capacity(orientation: str, titled: bool) -> float:
    """Lignes par page, avec une marge de sécurité d'une ligne (les filets des cellules)."""
    height = PAGE_MM[orientation][1] - MARGIN_TOP_MM - MARGIN_BOTTOM_MM - HEAD_MM - (TITLE_MM if titled else 0)
    return int(height / ROW_MM) - 1


def euros(cents, kind=MONEY, strong=False, whole=False) -> str:
    """1234567 → « 12 345,67 » (« 12 346 » à l'euro) ; 0 vide sauf sur les totaux ; solde : « D 12,00 »."""
    if cents is None or (cents == 0 and not strong):
        return ""
    if whole:
        if abs(cents) < 50 and not strong:
            return ""                                   # moins d'un demi-euro : ni « 0 » ni « -0 »
        if abs(cents) < 50:
            cents = 0
        text = f"{int((abs(cents) + 50) // 100):,}".replace(",", " ")
    else:
        text = f"{abs(cents) / 100:,.2f}".replace(",", " ").replace(".", ",")
    if kind == BALANCE:
        return f"{'D' if cents > 0 else 'C' if cents < 0 else ''} {text}".strip()
    return f"-{text}" if cents < 0 else text


def quantity(value) -> str:
    """Decimal('1234.500') → « 1 234,5 »."""
    text = f"{value:,.3f}".rstrip("0").rstrip(".")
    return text.replace(",", " ").replace(".", ",")


def cell(row, column, whole=False) -> str:
    value = row.cells.get(column.key)
    if column.numeric:
        return euros(value, column.kind, row.kind in STRONG, whole)
    if column.kind == DATE and value is not None:
        return value.strftime("%d/%m/%y")
    if column.kind == QUANTITY and value is not None:
        return quantity(value)
    return "" if value is None else str(value)


def row_cells(row, columns, whole=False) -> list[dict]:
    """Cellules d'une ligne : `{text, css, colspan, indent}`. Pieds et reports : libellé sur toutes les colonnes de
    texte du début (« Total mouvements », « Report »)."""
    if row.kind == "band":
        return [{"text": row.cells.get("band", ""), "css": "", "colspan": len(columns), "indent": 0}]
    out, i = [], 0
    if row.kind in ("footer", "carry"):
        while i < len(columns) and not columns[i].numeric:
            i += 1
        out.append({"text": row.cells.get("label", ""), "css": "", "colspan": max(i, 1), "indent": 0})
        i = max(i, 1)
    for column in columns[i:]:
        out.append({"text": cell(row, column, whole), "css": "num" if column.right else "", "colspan": 1,
                    "indent": row.indent if column.key == "label" else 0})
    return out


def _widths(columns, orientation) -> list[str]:
    usable = PAGE_MM[orientation][0] - 2 * MARGIN_SIDE_MM
    fixed = sum(c.width for c in columns)
    flexible = [c for c in columns if not c.width]
    share = (usable - fixed) / len(flexible) if flexible else 0
    return [f"{(c.width or share):.1f}mm" for c in columns]


def pages(doc: ReportDoc) -> list[dict]:
    """Pages à rendre : bloc, lignes (reports compris)."""
    out = []
    for block in doc.blocks:
        for rows in paginate(block, capacity(doc.orientation, bool(block.title))):
            out.append({"block": block, "rows": rows, "widths": _widths(block.columns, doc.orientation)})
    return out


def html(doc: ReportDoc, page_list: list[dict] | None = None, first: int = 1, total: int | None = None) -> str:
    """Document HTML des pages `page_list` (toutes par défaut), numérotées à partir de `first` sur `total` : la
    numérotation est explicite (pas de compteur CSS), ce qui permet le rendu par paquets."""
    page_list = pages(doc) if page_list is None else page_list
    logo = branding.logo_abspath()
    return render_template("editions/document.html", doc=doc, pages=page_list, first=first,
                           total=total or len(page_list), row_cells=row_cells, row_mm=ROW_MM,
                           logo=Path(logo).as_uri() if logo else None, margin_top=MARGIN_TOP_MM,
                           margin_bottom=MARGIN_BOTTOM_MM, margin_side=MARGIN_SIDE_MM,
                           size="A4 landscape" if doc.orientation == "landscape" else "A4")


def _write_pdf(document: str) -> bytes:
    from weasyprint import HTML
    return HTML(string=document, base_url="/").write_pdf()


def _write_pdf_subprocess(document: str) -> bytes:
    """Rendu dans un processus WeasyPrint à part (sa ligne de commande : HTML sur l'entrée, PDF sur la sortie).
    Pas de `fork` du serveur multi-fil, pas d'import de l'application."""
    done = subprocess.run([sys.executable, "-m", "weasyprint", "--base-url", "/", "-", "-"],
                          input=document.encode(), capture_output=True, timeout=300, check=False)
    if done.returncode != 0:
        raise RuntimeError(f"WeasyPrint : {done.stderr.decode(errors='replace')[-500:]}")
    return done.stdout


def render(doc: ReportDoc) -> bytes:
    """PDF de l'édition. Les longues éditions (grand livre complet) sont rendues par paquets de pages, dans des
    processus WeasyPrint en parallèle, puis assemblées : la numérotation des pages est explicite."""
    page_list = pages(doc)
    total = len(page_list)
    if total <= CHUNK_PAGES:
        return _write_pdf(html(doc, page_list, 1, total))
    chunks = [html(doc, page_list[i:i + CHUNK_PAGES], i + 1, total) for i in range(0, total, CHUNK_PAGES)]
    workers = min(MAX_WORKERS, os.cpu_count() or 1, len(chunks))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        parts = list(pool.map(_write_pdf_subprocess, chunks))
    import fitz
    merged = fitz.open()
    for part in parts:
        with fitz.open(stream=part, filetype="pdf") as pdf:
            merged.insert_pdf(pdf)
    return merged.tobytes(garbage=3, deflate=True)
