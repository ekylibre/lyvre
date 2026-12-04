"""Plaquette des comptes annuels (lot E, F6 de claudedocs/besoins_editions_comptables_exports.md).

Un seul PDF par exercice : couverture, sommaire paginé, identification, puis les états, chacun sur une nouvelle
page, et les pages optionnelles (balance, grand livre, journaux, balance âgée). Les pages de chaque état sont
calculées d'avance (`render_pdf.pages`) : le sommaire porte les numéros réels et le pied « Page x / y » couvre
toute la plaquette. Les états sont en euros sans centimes (F6.7), les pages optionnelles gardent les centimes.

Mention : « Provisoire » avant la clôture définitive, « À archiver » entre la clôture et l'archivage. Archivée,
la plaquette est figée comme le FEC (`fec.freeze`) : fichier conservé, empreinte enregistrée, servie telle quelle.
"""
import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from flask import current_app, render_template

from app.models import FiscalYear

from . import annex, editions, render_pdf
from .model import ReportDoc

OPTIONAL = {"balance": "Balance", "grand-livre": "Grand livre", "journaux": "Journaux",
            "balance-agee": "Balance âgée des tiers"}
FRONT_PAGES = 3                     # couverture, sommaire, identification
PROVISIONAL, TO_ARCHIVE = "Provisoire", "À archiver"


class PlaquetteError(Exception):
    pass


@dataclass
class Part:
    title: str
    doc: ReportDoc | None     # None : annexe (texte libre, `annex_sections`)
    pages: list
    first: int = 0
    annex_sections: list | None = None


def parse_options(value: str | None) -> list[str]:
    """Pages optionnelles (« balance,grand-livre ») dans l'ordre de la plaquette ; inconnue : erreur."""
    wanted = [v for v in (value or "").split(",") if v]
    unknown = [v for v in wanted if v not in OPTIONAL]
    if unknown:
        raise PlaquetteError(f"Page optionnelle inconnue : {', '.join(unknown)}.")
    return [key for key in OPTIONAL if key in wanted]


def mention(fy: FiscalYear) -> str | None:
    if not fy.is_final:
        return PROVISIONAL
    return None if fy.plaquette_sha256 else TO_ARCHIVE


def _statements(fy: FiscalYear, chart: str) -> list[tuple[str, str, dict]]:
    """(titre au sommaire, édition, paramètres) des états de la plaquette, selon le référentiel et les données."""
    from app.models import StockLine
    from app.services import stock_inventory

    parts = [("Compte de résultat", "compte-de-resultat", {"variation": "1"}),
             ("Bilan", "bilan", {}),
             ("Soldes intermédiaires de gestion", "sig", {"variation": "1"}),
             ("Compte de résultat détaillé", "compte-de-resultat-detaille", {})]
    if chart == "agri":
        parts.append(("Biens vivants et en-cours", "living-assets", {}))
    parts += [("Liste des immobilisations", "immobilisations", {}),
              ("Simulation des amortissements", "amortissements", {})]
    from .registers import loans_in
    if loans_in(fy):
        parts.append(("Échéancier des emprunts", "echeancier", {}))
    if stock_inventory.enabled() and StockLine.query.filter_by(fiscal_year_id=fy.id).first() is not None:
        parts.append(("Détail des stocks", "stocks", {}))
    return parts


def build_parts(fy: FiscalYear, options: list[str], chart: str) -> list[Part]:
    prev = (FiscalYear.query.filter(FiscalYear.start_date < fy.start_date)
            .order_by(FiscalYear.start_date.desc()).first())
    parts = []
    for title, edition, params in _statements(fy, chart):
        doc = replace(editions.build(edition, fy, prev, params, chart), whole_euros=True)
        parts.append(Part(title, doc, render_pdf.pages(doc)))
    sections = annex.validated_sections(fy)
    if sections:
        count = _annex_page_count(fy, sections)
        parts.append(Part("Annexe", None, [None] * count, annex_sections=sections))
    for key in options:
        doc = editions.build(key, fy, prev, {}, chart)
        parts.append(Part(OPTIONAL[key], doc, render_pdf.pages(doc)))
    page = FRONT_PAGES + 1
    for part in parts:
        part.first = page
        page += len(part.pages)
    return parts


def _identification(fy: FiscalYear, chart: str) -> list[tuple[str, str]]:
    from app.services import organization, tax_profile
    from app.services.instance_provisioning import CHARTS

    org = organization.get()
    address = ", ".join(p for p in (org.address_line1, org.address_line2,
                                    " ".join(x for x in (org.postal_code, org.city) if x)) if p)

    def regime(kind):
        row = tax_profile.current(kind, fy.end_date)
        return tax_profile.KINDS[kind]["values"].get(row.value, row.value) if row else ""

    periods = {"monthly": " (CA3 mensuelle)", "quarterly": " (CA3 trimestrielle)", "annual": " (CA12A)"}
    vat = regime("vat_regime") or (("Assujetti" + periods.get(fy.vat_period or "", "")) if fy.vat_liable
                                   else "Non assujetti")
    fiscal = " — ".join(v for v in (regime("income_tax"), regime("ba_regime")) if v)
    capital = (f"{org.share_capital_cents / 100:,.2f} €".replace(",", " ").replace(".", ",")
               if org.share_capital_cents else "")
    rows = [("Raison sociale", org.name or ""), ("Forme juridique", org.legal_form or org.legal_form_code or ""),
            ("SIREN", org.siren or ""), ("Code NAF", org.naf_code or ""), ("Adresse", address),
            ("Capital", capital), ("Régime de TVA", vat), ("Régime fiscal", fiscal),
            ("Référentiel comptable", CHARTS.get(chart, chart)),
            ("Exercice", f"du {fy.start_date:%d/%m/%Y} au {fy.end_date:%d/%m/%Y} ({fy.status_label.lower()})")]
    return [(k, v) for k, v in rows if v]


def _annex_html(fy: FiscalYear, sections, first: int, total: int, stamp: str | None) -> str:
    return render_template("editions/plaquette_annex.html", fy=fy, org=editions._organization(), sections=sections,
                           first=first, total=total, mention=stamp, generated_at=datetime.now())


def _annex_page_count(fy: FiscalYear, sections) -> int:
    """Pages de l'annexe (texte libre) : mesurées par un premier rendu, pour le sommaire et « Page x / y »."""
    from weasyprint import HTML
    return len(HTML(string=_annex_html(fy, sections, 1, 999, PROVISIONAL), base_url="/").render().pages)


def _front_html(fy: FiscalYear, parts: list[Part], total: int, chart: str, stamp: str | None) -> str:
    from app.services import branding

    logo = branding.logo_abspath()
    return render_template("editions/plaquette_front.html", fy=fy, org=editions._organization(), parts=parts,
                           total=total, identification=_identification(fy, chart), mention=stamp,
                           logo=Path(logo).as_uri() if logo and os.path.isfile(logo) else None,
                           generated_at=datetime.now())


def render(fy: FiscalYear, options: list[str], chart: str) -> bytes:
    """PDF de la plaquette (régénéré) : pages de garde puis états, rendus en parallèle et assemblés."""
    import fitz

    parts = build_parts(fy, options, chart)
    total = FRONT_PAGES + sum(len(p.pages) for p in parts)
    documents = [_front_html(fy, parts, total, chart, mention(fy))]
    for part in parts:
        if part.doc is None:
            documents.append(_annex_html(fy, part.annex_sections, part.first, total, mention(fy)))
            continue
        for i in range(0, len(part.pages), render_pdf.CHUNK_PAGES):
            chunk = part.pages[i:i + render_pdf.CHUNK_PAGES]
            documents.append(render_pdf.html(part.doc, chunk, part.first + i, total))
    workers = min(render_pdf.MAX_WORKERS, os.cpu_count() or 1, len(documents))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pdfs = list(pool.map(render_pdf._write_pdf_subprocess, documents))
    merged = fitz.open()
    for i, pdf_bytes in enumerate(pdfs):
        with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
            if i == 0 and pdf.page_count != FRONT_PAGES:
                raise PlaquetteError(f"Pages de garde : {pdf.page_count} pages au lieu de {FRONT_PAGES}.")
            merged.insert_pdf(pdf)
    if merged.page_count != total:
        raise PlaquetteError(f"Plaquette : {merged.page_count} pages produites, {total} attendues.")
    merged.set_toc([[1, "Couverture", 1], [1, "Sommaire", 2], [1, "Identification", 3]]
                   + [[1, p.title, p.first] for p in parts])
    merged.set_metadata({"title": f"Comptes annuels {fy.label} — {editions._organization()['name']}",
                         "producer": "Lyvre"})
    return merged.tobytes(garbage=3, deflate=True)


def filename(fy: FiscalYear) -> str:
    return f"plaquette_{editions._instance_slug()}_{editions._slug(fy.label)}.pdf"


# ------------------------------------------------------------------ archivage (F6.9)

def frozen(fy: FiscalYear) -> bytes:
    """Plaquette archivée, empreinte vérifiée."""
    path = os.path.join(current_app.instance_path, fy.plaquette_path)
    if not os.path.isfile(path):
        raise PlaquetteError("La plaquette archivée est introuvable.")
    with open(path, "rb") as fh:
        data = fh.read()
    if hashlib.sha256(data).hexdigest() != fy.plaquette_sha256:
        current_app.logger.error("Plaquette %s altérée : empreinte différente", path)
        raise PlaquetteError("La plaquette archivée a été modifiée depuis l'archivage (empreinte différente).")
    return data


def content(fy: FiscalYear, options: list[str], chart: str) -> bytes:
    """Plaquette servie : le fichier figé une fois archivée, sinon régénérée."""
    return frozen(fy) if fy.plaquette_sha256 else render(fy, options, chart)


def archive(fy: FiscalYear, options: list[str], chart: str, without_annex: bool = False) -> str:
    """Fige la plaquette d'un exercice clôturé définitivement (sans commit) ; renvoie l'empreinte. L'annexe doit
    être validée, sauf `without_annex` explicite (F6.9) : elle n'est alors pas dans la plaquette."""
    from app.services import attachments

    if not fy.is_final:
        raise PlaquetteError("La plaquette s'archive après la clôture définitive de l'exercice.")
    if fy.plaquette_sha256:
        raise PlaquetteError("La plaquette de cet exercice est déjà archivée.")
    if not annex.validated(fy) and not without_annex:
        raise PlaquetteError("Validez l'annexe avant d'archiver la plaquette, ou archivez-la sans annexe.")
    pdf = render(fy, options, chart)
    folder = attachments.instance_dir() / "plaquette"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / filename(fy)
    path.write_bytes(pdf)
    fy.plaquette_path = str(path.relative_to(current_app.instance_path))
    fy.plaquette_sha256 = hashlib.sha256(pdf).hexdigest()
    fy.plaquette_archived_at = datetime.utcnow()
    fy.plaquette_options = ",".join(options)
    return fy.plaquette_sha256
