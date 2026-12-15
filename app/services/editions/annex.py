"""Annexe des comptes annuels (lot F, F6.10 de claudedocs/besoins_editions_comptables_exports.md).

Quatre sections en texte libre (HTML simple : titres, listes, gras), par exercice. L'assistant de Lyvre les
pré-rédige **à la demande seulement** (bouton « Pré-rédiger »), à partir des données de l'exercice que ce module
lui transmet : états N et N-1, immobilisations acquises ou cédées, référentiel et méthodes d'amortissement. Ses
textes sont des brouillons : l'utilisateur les relit, les modifie, puis valide l'annexe, qui est alors figée.
La rouvrir est une action explicite, refusée une fois la plaquette archivée. La plaquette reprend le texte validé.

La pré-rédaction est une requête unique à l'API Claude, réponse imposée par un outil (une propriété HTML par
section). Elle est enregistrée dans une conversation `purpose = "annex"` (hors de la liste des conversations) :
ses tokens entrent dans le quota mensuel et le rapport d'usage de l'assistant.
"""
from __future__ import annotations

from datetime import datetime

from app.extensions import db
from app.models import AnnexSection, Asset, AssistantConversation, FiscalYear

SECTIONS = {
    "faits_marquants": "Faits marquants de l'exercice",
    "methodes": "Règles et méthodes comptables",
    "posterieurs": "Événements postérieurs à la clôture",
    "commentaire": "Commentaire de gestion",
}
GUIDES = {
    "faits_marquants": "les événements qui ont marqué l'exercice et expliquent les variations importantes "
                       "(investissements, cessions, évolution de l'activité, du chiffre d'affaires, des charges)",
    "methodes": "le référentiel comptable appliqué, les principes généraux (continuité d'exploitation, permanence "
                "des méthodes, indépendance des exercices), l'évaluation des immobilisations et leurs modes et "
                "durées d'amortissement, l'évaluation des stocks et des créances",
    "posterieurs": "les événements postérieurs à la clôture : tu ne les connais pas, écris une phrase prudente "
                   "à compléter, entre crochets",
    "commentaire": "la lecture des soldes intermédiaires de gestion, de la rentabilité, de la structure du bilan "
                   "et de la trésorerie, avec les chiffres N et N-1 et leurs variations",
}
TOOL = "rediger_annexe"
MAX_TOKENS = 8_000
SYSTEM = """Tu rédiges l'annexe des comptes annuels d'une structure française, pour son expert-comptable et ses \
dirigeants. Ton professionnel, sobre, au présent, en français. Tu n'utilises que les chiffres et les faits fournis : \
n'invente rien. Ce que les données ne disent pas s'écrit entre crochets, à compléter (« [À compléter : …] »). \
Montants en euros sans centimes, avec une espace pour les milliers (« 12 345 € ») ; pourcentages à une décimale. \
Chaque section est du HTML simple : <h3>, <p>, <ul>, <li>, <strong>, <em> seulement, sans tableau ni style. \
Ne répète pas le titre de la section. Ton texte est un brouillon que l'utilisateur relira et validera."""


class AnnexError(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.message, self.status = message, status


# ------------------------------------------------------------------ lecture

def rows(fy: FiscalYear) -> dict[str, AnnexSection | None]:
    found = {s.key: s for s in AnnexSection.query.filter_by(fiscal_year_id=fy.id)}
    return {key: found.get(key) for key in SECTIONS}


def validated(fy: FiscalYear) -> bool:
    return fy.annex_validated_at is not None


def _user(user_id):
    from app.models import User
    user = db.session.get(User, user_id) if user_id else None
    return (user.full_name or user.email) if user else None


def _iso(value):
    return value.isoformat(timespec="minutes") if value else None


def payload(fy: FiscalYear) -> dict:
    sections = []
    for key, row in rows(fy).items():
        origin = None
        if row is not None and row.drafted_at:
            origin = "assistant_edited" if row.edited else "assistant"
        elif row is not None and row.body_html:
            origin = "manual"
        sections.append({"key": key, "title": SECTIONS[key], "body_html": row.body_html if row else "",
                         "origin": origin, "drafted_at": _iso(row.drafted_at) if row else None,
                         "updated_at": _iso(row.updated_at) if row else None,
                         "updated_by": _user(row.updated_by_user_id) if row else None})
    return {"status": "validated" if validated(fy) else "draft", "sections": sections,
            "validated_at": _iso(fy.annex_validated_at), "validated_by": _user(fy.annex_validated_by_user_id),
            "archived": bool(fy.plaquette_sha256)}


def validated_sections(fy: FiscalYear) -> list[tuple[str, str]]:
    """(titre, HTML) des sections non vides de l'annexe validée, pour la plaquette ; [] si non validée."""
    if not validated(fy):
        return []
    return [(SECTIONS[key], row.body_html) for key, row in rows(fy).items() if row is not None and row.body_html.strip()]


# ------------------------------------------------------------------ écriture

def _editable(fy: FiscalYear) -> None:
    if validated(fy):
        raise AnnexError("L'annexe est validée : rouvrez-la pour la modifier.")


def _row(fy: FiscalYear, key: str) -> AnnexSection:
    if key not in SECTIONS:
        raise AnnexError("Section de l'annexe inconnue.", 404)
    row = AnnexSection.query.filter_by(fiscal_year_id=fy.id, key=key).first()
    if row is None:
        row = AnnexSection(fiscal_year_id=fy.id, key=key, body_html="", edited=False)
        db.session.add(row)
    return row


def _clean(body: str) -> str:
    from app.services.lease_documents import sanitize
    text = sanitize(body or "")
    return "" if text in ("<p></p>", "<p><br></p>") else text


def save(fy: FiscalYear, key: str, body: str, user_id: int | None) -> AnnexSection:
    """Texte d'une section, saisi ou modifié par l'utilisateur (sans commit)."""
    _editable(fy)
    row = _row(fy, key)
    text = _clean(body)
    if text != row.body_html:
        row.body_html = text
        row.edited = row.drafted_at is not None
        row.updated_at, row.updated_by_user_id = datetime.utcnow(), user_id
    return row


def validate(fy: FiscalYear, user_id: int | None) -> None:
    _editable(fy)
    if not any(r is not None and r.body_html.strip() for r in rows(fy).values()):
        raise AnnexError("L'annexe est vide : rédigez au moins une section avant de la valider.", 422)
    fy.annex_validated_at, fy.annex_validated_by_user_id = datetime.utcnow(), user_id


def reopen(fy: FiscalYear) -> None:
    if not validated(fy):
        raise AnnexError("L'annexe n'est pas validée.")
    if fy.plaquette_sha256:
        raise AnnexError("La plaquette est archivée : son annexe ne peut plus être rouverte.")
    fy.annex_validated_at = fy.annex_validated_by_user_id = None


# ------------------------------------------------------------------ données transmises à l'assistant

def _lines(doc, kinds=None) -> list[str]:
    from .render_pdf import euros
    out, heading = [], ""
    for block in doc.blocks:
        for section in block.sections:
            for row in [*section.rows, *section.footer]:
                if row.kind == "section":
                    heading = str(row.cells.get("label") or "").strip()
                if kinds and row.kind not in kinds:
                    continue
                n, p = row.cells.get("n"), row.cells.get("p")
                if not n and not p:
                    continue
                values = [f"N = {euros(n or 0, whole=True, strong=True)} €"]
                if p is not None:
                    values.append(f"N-1 = {euros(p, whole=True, strong=True)} €")
                label = str(row.cells.get("label") or "").strip()
                prefix = f"{heading} › " if kinds is None and heading and row.kind == "row" else ""
                out.append(f"- {prefix}{label} : {', '.join(values)}")
    return out


def facts(fy: FiscalYear, chart: str) -> str:
    """Données de l'exercice, en texte, pour la pré-rédaction (rien d'autre n'est transmis à l'assistant)."""
    from . import editions
    from .plaquette import _identification
    from .render_pdf import euros

    prev = (FiscalYear.query.filter(FiscalYear.start_date < fy.start_date)
            .order_by(FiscalYear.start_date.desc()).first())
    parts = ["# Identification"] + [f"- {k} : {v}" for k, v in _identification(fy, chart)]
    parts.append(f"- Exercice précédent : {prev.label if prev else 'aucun (premier exercice dans Lyvre)'}")
    parts += ["", "# Compte de résultat (totaux et résultats)"]
    parts += _lines(editions.build("compte-de-resultat", fy, prev, {}, chart), {"total", "result", "subtotal"})
    parts += ["", "# Soldes intermédiaires de gestion"]
    parts += _lines(editions.build("sig", fy, prev, {}, chart))
    parts += ["", "# Bilan (postes non nuls, montants nets)"]
    parts += _lines(editions.build("bilan", fy, prev, {}, chart))
    acquired = (Asset.query.filter(Asset.parent_id.is_(None), Asset.acquired_on >= fy.start_date,
                                   Asset.acquired_on <= fy.end_date).order_by(Asset.acquired_on).all())
    disposed = Asset.query.filter(Asset.disposal_date >= fy.start_date, Asset.disposal_date <= fy.end_date).all()
    parts += ["", "# Immobilisations acquises sur l'exercice"]
    parts += [f"- {a.label} : {euros(a.acquisition_cents, whole=True)} €, le {a.acquired_on:%d/%m/%Y}"
              for a in acquired] or ["- aucune"]
    parts += ["", "# Immobilisations cédées ou sorties sur l'exercice"]
    parts += [f"- {a.label} : le {a.disposal_date:%d/%m/%Y}"
              + (f", prix {euros(a.disposal_price_cents, whole=True)} €" if a.disposal_price_cents else "")
              for a in disposed] or ["- aucune"]
    methods = (db.session.query(Asset.method, db.func.min(Asset.duration_months), db.func.max(Asset.duration_months),
                                db.func.count(Asset.id))
               .filter(Asset.parent_id.is_(None), Asset.disposal_date.is_(None)).group_by(Asset.method).all())
    labels = {"linear": "linéaire", "degressive": "dégressif", "none": "non amortissable"}
    parts += ["", "# Modes d'amortissement des immobilisations en service"]
    parts += [f"- {labels.get(m, m)} : {count} fiche(s)"
              + (f", durées de {lo // 12} à {hi // 12} ans" if lo and hi else "")
              for m, lo, hi, count in methods] or ["- aucune immobilisation"]
    return "\n".join(parts)


# ------------------------------------------------------------------ pré-rédaction

def _tool(keys: list[str]) -> dict:
    return {"name": TOOL, "description": "Enregistre le brouillon des sections demandées de l'annexe, en HTML simple.",
            "input_schema": {"type": "object", "required": keys, "additionalProperties": False,
                             "properties": {k: {"type": "string", "description": f"{SECTIONS[k]} : {GUIDES[k]}."}
                                            for k in keys}}}


def available() -> bool:
    """L'assistant existe pour cette structure et il est activé et configuré pour l'instance."""
    from app.services import external_config
    from app.services.assistant import settings
    return external_config.applies(settings.SERVICE) and settings.available()


def draft(fy: FiscalYear, keys: list[str], chart: str, user_id: int, instance_key: str) -> list[str]:
    """Pré-rédige les sections `keys` (remplace leur texte, sans commit des sections) ; renvoie les clés écrites."""
    from app.services.assistant import loop, settings

    _editable(fy)
    if not keys or any(k not in SECTIONS for k in keys):
        raise AnnexError("Section de l'annexe inconnue.", 404)
    if not available():
        raise AnnexError("L'assistant n'est pas configuré pour cette instance : rédigez l'annexe à la main.")
    left = loop.quota_left()
    if left is not None and left <= 0:
        raise AnnexError("Quota mensuel de l'assistant atteint (Configuration › Intégrations).", 429)
    from app.provisioning import assistant as platform
    if platform.cap_reached():
        raise AnnexError(loop.PLATFORM_CAP_REACHED, 429)
    if not loop.acquire(instance_key):
        raise AnnexError("L'assistant est déjà occupé pour cette instance : réessayez dans un instant.", 429)
    try:
        question = (f"Pré-rédige ces sections de l'annexe de l'exercice {fy.label} : "
                    + ", ".join(SECTIONS[k] for k in keys) + ".\n\n" + facts(fy, chart))
        conversation = AssistantConversation(user_id=user_id, fiscal_year_id=fy.id, purpose="annex",
                                             title=f"Annexe {fy.label} : pré-rédaction")
        db.session.add(conversation)
        db.session.flush()
        loop._save(conversation, "user", [{"type": "text", "text": question}])
        model = settings.model()
        try:
            response = settings.client(timeout=180).messages.create(
                model=model, max_tokens=MAX_TOKENS, system=SYSTEM, tools=[_tool(keys)],
                tool_choice={"type": "tool", "name": TOOL},
                messages=[{"role": "user", "content": question}])
        except RuntimeError as exc:
            raise AnnexError(str(exc)) from None
        except Exception as exc:  # noqa: BLE001 — erreur de l'API rendue à l'interface, en français
            raise AnnexError(settings.describe_error(exc), 502) from None
        u = response.usage
        loop._save(conversation, "assistant", loop._blocks(response), model=getattr(response, "model", model),
                   stop_reason=response.stop_reason, input_tokens=u.input_tokens or 0,
                   output_tokens=u.output_tokens or 0,
                   cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
                   cache_creation_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0)
        if response.stop_reason == "refusal":
            raise AnnexError("L'assistant n'a pas pu pré-rédiger l'annexe : rédigez-la à la main.", 502)
        use = next((b for b in response.content if b.type == "tool_use" and b.name == TOOL), None)
        texts = use.input if use is not None and isinstance(use.input, dict) else {}
        written, now = [], datetime.utcnow()
        for key in keys:
            body = _clean(str(texts.get(key) or ""))
            if not body:
                continue
            row = _row(fy, key)
            row.body_html, row.drafted_at, row.edited = body, now, False
            row.updated_at, row.updated_by_user_id = now, user_id
            written.append(key)
        if not written:
            raise AnnexError("L'assistant n'a rien rédigé (réponse incomplète) : réessayez.", 502)
        return written
    finally:
        loop.release(instance_key)
