"""Cellule « calculette » (lot TB4, design_tableau_de_bord_parametrable.md § 5) : le résultat d'une calculette choisie
(réglage `code`), en trois groupes :

- **A**, calculettes préremplies sur les données de la structure (module avec `prefill`) : recalculées à chaque
  affichage ; une donnée qui manque (pas de bail, pas d'exploitant…) est signalée au lieu d'un résultat (CA-2) ;
- **B**, réglementaires : recalculées sur la dernière simulation, avec l'échéance (`Result.due`) et son ton ;
- **C**, les autres : recalculées sur la dernière simulation ; sans simulation, invitation au premier calcul (CA-1).

Une calculette qui interroge un service extérieur (`REMOTE`) n'est pas recalculée : la cellule montre les chiffres
mémorisés lors du calcul.
"""
from __future__ import annotations

from datetime import date

DUE_SOON_DAYS = 90


def group(module, chart: str | None) -> str:
    spec = module.SPEC
    if hasattr(module, "prefill") and chart in spec.charts:
        return "A"
    return "B" if spec.category == "regulatory" else "C"


def tone(due: date | None, today: date) -> str | None:
    """lichen : plus de 90 jours ; paille : 90 jours ou moins ; brique : échéance dépassée."""
    if due is None:
        return None
    days = (due - today).days
    return "brique" if days < 0 else "paille" if days <= DUE_SOON_DAYS else "lichen"


def calculator(ctx, fy, settings, today: date | None = None) -> dict | None:
    from app.services import calculators as calc
    from app.services.calculators import CalculatorError
    from app.services.dashboard import calculator_memory

    today = today or date.today()
    code = settings.get("code")
    module = calc.registry().get(code) if isinstance(code, str) else None
    if module is None or ctx.chart not in module.SPEC.charts:
        return None
    spec = module.SPEC
    kind = group(module, ctx.chart)
    out = {"code": spec.code, "title": spec.title, "group": kind, "link": f"/outils/{spec.code}",
           "headline": [], "due": None, "tone": None, "at": None, "message": None}
    memory = calculator_memory.last(spec.code)
    if getattr(module, "REMOTE", False):
        if memory is None or not memory.get("headline"):
            return {**out, "status": "empty"}
        return {**out, "status": "ok", "headline": memory["headline"][:2], "at": memory["at"], "simulated": True}

    raw, origins = dict(memory["values"]) if memory else {}, {}
    if kind == "A":
        cctx = calc.Context(chart=ctx.chart)
        options = module.prefill_options(cctx) if hasattr(module, "prefill_options") else None
        if options == []:
            empty = getattr(module, "PREFILL_EMPTY", None) or "données à saisir"
            return {**out, "status": "missing", "message": f"Calcul impossible : {empty}."}
        if options:
            cctx.choice = options[0]["value"]
        for key, filled in module.prefill(cctx).items():           # les données de la structure d'abord
            raw[key], origins[key] = filled.get("value"), filled.get("origin")
    elif memory is None:
        return {**out, "status": "empty"}
    try:
        result = calc.run(module, raw, origins)
    except CalculatorError as exc:
        if exc.status != 422:
            return {**out, "status": "error", "message": exc.message}
        label = next((i.label for i in spec.inputs if i.key == exc.field), None)
        empty = exc.field is not None and raw.get(exc.field) in (None, "")
        return {**out, "status": "missing",
                "message": f"Donnée manquante : {label}." if label and empty else exc.message}
    due = date.fromisoformat(result["due"]) if result.get("due") else None
    return {**out, "status": "ok", "headline": result["headline"][:2], "due": result.get("due"),
            "tone": tone(due, today), "warning": (result["warnings"] or [None])[0],
            "at": today.isoformat() if kind == "A" else memory["at"], "simulated": kind != "A"}
