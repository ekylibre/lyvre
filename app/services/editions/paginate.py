"""Découpage d'un bloc en pages, calculé en Python (décision E1, claudedocs/design_editions_exports.md § 5.1).

Chaque ligne a une hauteur fixe exprimée en unités (une ligne de détail = 1). Les reports sont donc exacts :
- `carry="page"` (Balance) : « Report » en haut de chaque page sauf la première, « À reporter » en bas de chaque
  page sauf la dernière, sur les lignes `carry` ;
- `carry="section"` (grand livre) : une section coupée reprend son bandeau et une ligne « Cumul antérieur ».
Un bandeau n'est jamais laissé seul en bas de page.
"""
from .model import Block, Row

BAND_HEIGHT = 1.5
CARRY_LABELS = ("Report", "À reporter", "Cumul antérieur")


def height(row: Row) -> float:
    return BAND_HEIGHT if row.kind == "band" else 1


def _band(section) -> Row:
    return Row("band", {"band": section.title})


def paginate(block: Block, capacity: float) -> list[list[Row]]:
    """Pages du bloc (listes de lignes à rendre, lignes de report comprises). `capacity` en unités."""
    keys = block.money_keys()
    page_carry = block.carry == "page"
    section_carry = block.carry == "section"
    reserve = 1 if page_carry else 0      # place de « À reporter »
    pages: list[list[Row]] = []
    page: list[Row] = []
    used = 0.0
    carried = dict.fromkeys(keys, 0)      # reports de page

    def close_page():
        nonlocal page, used
        if page_carry:
            page.append(Row("carry", {"label": "À reporter", **carried}))
        pages.append(page)
        page, used = [], 0.0
        if page_carry:
            page.append(Row("carry", {"label": "Report", **carried}))
            used += 1

    for section in block.sections:
        entries = ([_band(section)] if section.title else []) + list(section.rows) + list(section.footer)
        cumul = dict.fromkeys(keys, 0)
        last_running = None
        started = False                   # au moins une ligne de la section déjà posée
        for i, row in enumerate(entries):
            need = height(row)
            if row.kind == "band" and i + 1 < len(entries):
                need += height(entries[i + 1])        # pas de bandeau orphelin
            if page and used + need > capacity - reserve:
                close_page()
                if section_carry and started and section.title:
                    page.append(_band(section))
                    cells = {k: cumul[k] for k in keys}
                    if last_running is not None:
                        cells["running_cents"] = last_running
                    page.append(Row("carry", {"label": "Cumul antérieur", **cells}))
                    used += BAND_HEIGHT + 1
            page.append(row)
            used += height(row)
            if row.kind != "band":
                started = True
            if row.carry:
                for k in keys:
                    if k == "running_cents":
                        continue
                    value = row.cells.get(k) or 0
                    cumul[k] += value
                    if page_carry:
                        carried[k] += value
                if "running_cents" in row.cells:
                    last_running = row.cells["running_cents"]
    if page or not pages:
        pages.append(page)
    return pages
