"""Assistant Claude fourni par la plateforme (recette : billing l'active par Instance ; doc/provisioning.md).

billing pose, par ``PATCH /accounts/{farm_id}/assistant``, un réglage rangé dans ``ProvisioningAccount.quotas``
sous la clé ``assistant`` :

    {"platform": true, "monthly_cap_cents": 500, "prices_version": "2026-12-15",
     "prices": {"claude-haiku-5-5": {"input": 9.2, "output": 46, "cache_write": 11.5, "cache_read": 0.92}}}

- la clé de l'API vient de ``ASSISTANT_PLATFORM_API_KEY`` (environnement du serveur), et seulement pour ces
  Instances : elle n'est jamais en base, ni montrée, ni modifiable par l'Instance ;
- les prix sont en centimes d'euro par million de jetons (table tenue par billing) ; le coût du mois civil
  arrête l'assistant à 100 % du plafond (``cap_reached``) ;
- le relevé d'usage reçoit des compteurs à plat (``counters``), sans aucun texte de conversation.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from flask import current_app, g, has_app_context
from sqlalchemy import func, text

from app.extensions import db

KEY = "assistant"
PRICE_FIELDS = ("input", "output", "cache_write", "cache_read")
MAX_CAP_CENTS = 1_000_000           # 10 000 € : garde-fou contre une saisie erronée
_UNSET = object()


class AssistantSettingsError(ValueError):
    pass


def validate(data: dict) -> dict:
    """Réglage reçu de billing → forme rangée ; lève AssistantSettingsError."""
    if not isinstance(data, dict) or not isinstance(data.get("platform"), bool):
        raise AssistantSettingsError("platform : booléen attendu.")
    if not data["platform"]:
        return {"platform": False}
    cap = data.get("monthly_cap_cents")
    if not isinstance(cap, int) or isinstance(cap, bool) or not 0 < cap <= MAX_CAP_CENTS:
        raise AssistantSettingsError("monthly_cap_cents : entier positif attendu.")
    prices = data.get("prices")
    if not isinstance(prices, dict) or not prices:
        raise AssistantSettingsError("prices : table des prix par modèle attendue.")
    clean = {}
    for model, row in prices.items():
        if not isinstance(row, dict):
            raise AssistantSettingsError(f"prices.{model} : objet attendu.")
        values = {}
        for field in PRICE_FIELDS:
            value = row.get(field)
            if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
                raise AssistantSettingsError(f"prices.{model}.{field} : nombre positif attendu.")
            values[field] = float(value)
        clean[str(model)[:100]] = values
    return {"platform": True, "monthly_cap_cents": cap, "prices": clean,
            "prices_version": str(data.get("prices_version") or "")[:40]}


def of_account(account) -> dict | None:
    """Réglage actif d'un compte de billing (None : assistant non fourni par la plateforme)."""
    value = account.quotas_dict().get(KEY) if account is not None else None
    return value if isinstance(value, dict) and value.get("platform") else None


def save(account, data: dict) -> dict:
    quotas = account.quotas_dict()
    if data.get("platform"):
        quotas[KEY] = data
    else:
        quotas.pop(KEY, None)
    account.quotas = json.dumps(quotas)
    account.updated_at = datetime.utcnow()
    db.session.commit()
    return view(account)


def view(account) -> dict:
    settings = of_account(account)
    if settings is None:
        return {"platform": False}
    return {"platform": True, "monthly_cap_cents": settings["monthly_cap_cents"],
            "prices_version": settings.get("prices_version") or "", "key_available": bool(platform_key())}


def platform_key() -> str:
    return (current_app.config.get("ASSISTANT_PLATFORM_API_KEY") or "").strip() if has_app_context() else ""


def current() -> dict | None:
    """Réglage de la plateforme pour l'Instance courante (mis en cache pour la requête ou la tâche)."""
    if not has_app_context():
        return None
    from app.tenant import current_instance
    inst = current_instance()
    if inst is None:
        return None
    cached = getattr(g, "_platform_assistant", _UNSET)
    if cached is not _UNSET and cached[0] == inst.id:
        return cached[1]
    from app.models.provisioning import ProvisioningAccount
    account = db.session.query(ProvisioningAccount).filter_by(instance_id=inst.id).first()
    value = of_account(account)
    g._platform_assistant = (inst.id, value)
    return value


def provided_key() -> str | None:
    """Clé de la plateforme si l'Instance courante en bénéficie."""
    key = platform_key()
    return key if key and current() is not None else None


# ------------------------------------------------------------------ coût

def _price(prices: dict, model: str | None) -> dict:
    if model in prices:
        return prices[model]
    # Modèle absent de la table : le plus cher, par prudence.
    return max(prices.values(), key=lambda p: p["output"])


def cost_cents(prices: dict, rows) -> float:
    """Coût (centimes) de lignes (model, input, output, cache_read, cache_write)."""
    if not prices:
        return 0.0
    total = 0.0
    for model, tin, tout, cread, cwrite in rows:
        p = _price(prices, model)
        total += (int(tin or 0) * p["input"] + int(tout or 0) * p["output"] + int(cread or 0) * p["cache_read"]
                  + int(cwrite or 0) * p["cache_write"]) / 1_000_000
    return total


def _month_start(today: date | None = None) -> datetime:
    today = today or date.today()
    return datetime(today.year, today.month, 1)


def month_cost_cents(settings: dict, today: date | None = None) -> float:
    """Coût du mois civil de l'Instance courante (session de l'Instance)."""
    from app.models.assistant import AssistantMessage
    rows = (db.session.query(AssistantMessage.model, func.sum(AssistantMessage.input_tokens),
                             func.sum(AssistantMessage.output_tokens), func.sum(AssistantMessage.cache_read_tokens),
                             func.sum(AssistantMessage.cache_creation_tokens))
            .filter(AssistantMessage.created_at >= _month_start(today), AssistantMessage.role == "assistant")
            .group_by(AssistantMessage.model).all())
    return cost_cents(settings["prices"], rows)


def cap_reached(today: date | None = None) -> bool:
    """Plafond mensuel atteint pour l'Instance courante (toujours faux hors assistant de la plateforme)."""
    settings = current()
    if settings is None:
        return False
    return month_cost_cents(settings, today) >= settings["monthly_cap_cents"]


def month_view(today: date | None = None) -> dict | None:
    settings = current()
    if settings is None:
        return None
    return {"cap_cents": settings["monthly_cap_cents"], "cost_cents": round(month_cost_cents(settings, today), 2)}


# ------------------------------------------------------------------ relevé d'usage

TOKENS_SQL = ("SELECT model, sum(input_tokens), sum(output_tokens), sum(cache_read_tokens), "
              "sum(cache_creation_tokens) FROM assistant_messages WHERE role = 'assistant'{since} GROUP BY model")
MESSAGES_SQL = "SELECT count(*) FROM assistant_messages WHERE role = 'user' AND kind = 'text'{since}"
USERS_SQL = ("SELECT count(DISTINCT c.user_id) FROM assistant_messages m JOIN assistant_conversations c "
             "ON c.id = m.conversation_id WHERE m.role = 'user' AND m.kind = 'text' AND m.created_at >= :since")
SINCE = " AND created_at >= :since"


def _sql_time(value: datetime) -> str:
    """Horodatage comparable aux colonnes DateTime de SQLite (texte « AAAA-MM-JJ HH:MM:SS »)."""
    return value.strftime("%Y-%m-%d %H:%M:%S")


def usage_counters(conn, settings: dict | None, now: datetime | None = None) -> dict:
    """Compteurs de l'assistant pour le relevé de billing (nombres à plat ; coût selon les prix de billing)."""
    now = now or datetime.utcnow()
    month = {"since": _sql_time(_month_start(now.date()))}
    total_tokens = conn.execute(text(TOKENS_SQL.format(since=""))).all()
    month_tokens = conn.execute(text(TOKENS_SQL.format(since=SINCE)), month).all()
    prices = (settings or {}).get("prices") or {}
    return {
        "assistant_messages_total": int(conn.execute(text(MESSAGES_SQL.format(since=""))).scalar() or 0),
        "assistant_messages_month": int(conn.execute(text(MESSAGES_SQL.format(since=SINCE)), month).scalar() or 0),
        "assistant_users_30d": int(conn.execute(text(USERS_SQL), {"since": _sql_time(now - timedelta(days=30))}).scalar() or 0),
        "assistant_input_tokens_total": sum(int(r[1] or 0) for r in total_tokens),
        "assistant_output_tokens_total": sum(int(r[2] or 0) for r in total_tokens),
        "assistant_cache_read_tokens_total": sum(int(r[3] or 0) for r in total_tokens),
        "assistant_cache_write_tokens_total": sum(int(r[4] or 0) for r in total_tokens),
        "assistant_cost_cents_total": round(cost_cents(prices, total_tokens), 2),
        "assistant_cost_cents_month": round(cost_cents(prices, month_tokens), 2),
        "assistant_cap_cents": int((settings or {}).get("monthly_cap_cents") or 0),
    }
