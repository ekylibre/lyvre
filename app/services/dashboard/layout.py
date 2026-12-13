"""Tableau d'un utilisateur : lecture (défaut si rien n'est enregistré), validation, filtrage (design § 3.2, C-3).

Format : `{"version": 1, "cells": [{"id", "type", "size", "settings"}]}`, 30 cellules et 8 Ko au plus. Un JSON
illisible ou d'une version inconnue donne le défaut, avec un avertissement au journal (NFR-4).
"""
from __future__ import annotations

import json
import logging

from . import catalog, defaults
from .catalog import SIZES, Context

log = logging.getLogger(__name__)

VERSION = 1
MAX_CELLS = 30
MAX_BYTES = 8 * 1024


class LayoutError(ValueError):
    """Tableau refusé (422) ; `fields` : message par cellule (`cells[2].size`…)."""

    def __init__(self, message: str, fields: dict | None = None):
        super().__init__(message)
        self.fields = fields or {}


def default_layout(ctx: Context) -> dict:
    cells = [{"id": f"c{i}", "type": key, "size": size, "settings": {}}
             for i, (key, size) in enumerate(defaults.cells_for(ctx), start=1)]
    return {"version": VERSION, "cells": [c for c in cells if catalog.is_available(c["type"], ctx)]}


def _readable(stored) -> bool:
    return (isinstance(stored, dict) and stored.get("version") == VERSION and isinstance(stored.get("cells"), list))


def filtered(layout: dict, ctx: Context) -> dict:
    """Cellules affichables : type connu et disponible (C-3), taille permise (sinon celle par défaut du type)."""
    cells = []
    for cell in layout["cells"]:
        kind = catalog.get(cell.get("type")) if isinstance(cell, dict) else None
        if kind is None or not kind.available(ctx):
            continue
        size = cell.get("size") if cell.get("size") in kind.sizes else kind.default_size
        settings = cell.get("settings") if isinstance(cell.get("settings"), dict) else {}
        cells.append({"id": str(cell.get("id") or f"c{len(cells) + 1}"), "type": kind.key, "size": size,
                      "settings": settings})
    return {"version": VERSION, "cells": cells}


def for_user(ctx: Context, stored) -> tuple[dict, bool]:
    """(tableau à afficher, est-ce le défaut) depuis la valeur enregistrée (`None` : défaut)."""
    if stored is None:
        return default_layout(ctx), True
    if not _readable(stored):
        log.warning("Tableau de bord enregistré illisible (version %r) : tableau par défaut",
                    stored.get("version") if isinstance(stored, dict) else type(stored).__name__)
        return default_layout(ctx), True
    return filtered(stored, ctx), False


def settings_problem(kind, settings) -> str | None:
    """Réglages d'une cellule contrôlés par son `settings_schema` (catalog.py) ; `None` s'ils sont acceptables.

    Un identifiant (`kind: option`) n'est vérifié qu'à la lecture des données : un compte supprimé rend la cellule
    indisponible, pas le tableau (design § 3.2)."""
    if not isinstance(settings, dict):
        return "Réglages invalides."
    for name, value in settings.items():
        spec = kind.settings_schema.get(name)
        if spec is None:
            return f"Réglage inconnu : {name}."
        if value is None:
            continue
        if spec.get("kind") == "choice" and value not in [c["value"] for c in spec.get("choices", [])]:
            return f"Valeur non permise pour {spec.get('label', name)}."
        if spec.get("kind") == "option" and (isinstance(value, bool) or not isinstance(value, (int, str))
                                             or not str(value).strip() or len(str(value)) > 40):
            return f"Valeur non permise pour {spec.get('label', name)}."
    return None


def parse_settings(kind, args) -> dict:
    """Réglages d'une cellule lus dans la requête de ses données (`?bank_account_id=3`), limités à son schéma."""
    out = {}
    for name, spec in kind.settings_schema.items():
        raw = args.get(name)
        if raw in (None, ""):
            continue
        if spec.get("kind") == "option" and str(raw).isdigit():
            raw = int(raw)
        out[name] = raw
    return out if settings_problem(kind, out) is None else {}


def validate(payload, ctx: Context) -> dict:
    """Tableau envoyé par l'écran (lot TB2), normalisé ; `LayoutError` s'il est refusé."""
    if not isinstance(payload, dict) or not isinstance(payload.get("cells"), list):
        raise LayoutError("Tableau attendu : {version, cells}.")
    if len(json.dumps(payload, ensure_ascii=False).encode()) > MAX_BYTES:
        raise LayoutError("Tableau trop volumineux.")
    cells = payload["cells"]
    if len(cells) > MAX_CELLS:
        raise LayoutError(f"{MAX_CELLS} cellules au plus.", {"cells": f"{MAX_CELLS} cellules au plus."})
    fields, seen, out = {}, set(), []
    for i, cell in enumerate(cells):
        where = f"cells[{i}]"
        if not isinstance(cell, dict):
            fields[where] = "Cellule invalide."
            continue
        kind = catalog.get(cell.get("type"))
        if kind is None or not kind.available(ctx):
            fields[f"{where}.type"] = "Cellule inconnue ou indisponible pour cette structure."
            continue
        size = cell.get("size", kind.default_size)
        if size not in SIZES or size not in kind.sizes:
            fields[f"{where}.size"] = "Taille non permise pour cette cellule."
        settings = cell.get("settings", {})
        problem = settings_problem(kind, settings)
        if problem:
            fields[f"{where}.settings"] = problem
        cell_id = str(cell.get("id") or f"c{i + 1}")[:20]
        if cell_id in seen:
            fields[f"{where}.id"] = "Identifiant de cellule en double."
        seen.add(cell_id)
        out.append({"id": cell_id, "type": kind.key, "size": size, "settings": settings})
    if fields:
        raise LayoutError("Tableau invalide.", fields)
    return {"version": VERSION, "cells": out}
