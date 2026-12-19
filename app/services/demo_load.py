"""Démo unifiée GAEC JOULIN (demo.lyvre.org, lot W4) : chargement depuis ekylibre/demo-data.

Le jeu (partie `lyvre/`, formats `lyvre-demo/1` et `lyvre-demo/2`) est daté comme si la campagne en cours était l'année de référence
(2026). Au chargement, toutes les dates sont décalées de `année du jour (Paris) − année de référence` (le 29 février
devient le 28) et ce qui tombe après aujourd'hui est écarté : une démo chargée en mars ne montre ni facture de
juillet ni règlement à venir.

Étapes (`load`) :

1. **Archive** : clone local (`path`) ou archive de l'étiquette GitHub (`ref`, `latest` = dernière version
   publiée), gardée en cache ; chaque fichier de `lyvre/` est vérifié contre les SHA-256 du manifeste.
2. **Base à part** `tenants/gaec-joulin.db.part`, inscrite comme instance de chargement le temps du travail :
   profil et exercices repris d'un FEC, comme le jeu d'essai agricole (`scripts/agri_fixtures/load.py`) : N-2 et
   N-1 au format 1, N-2 seul au format 2. Puis les exercices saisis (`entered_years` puis `current_year` du profil :
   `n1/` puis `n/` au format 2, `n/` seul au format 1) par l'API JSON, comme un utilisateur : tiers, catalogue,
   ventes émises et encaissées, bons de livraison facturés, achats comptabilisés et réglés, immobilisations, aides,
   écritures diverses. Avant d'ouvrir un exercice, le précédent reçoit son inventaire de clôture (`n/stock.json`)
   et, s'il a été saisi, ses dotations aux amortissements, puis il est clos (provisoirement) et ses à-nouveaux
   ouvrent le suivant. Les règlements datés de l'exercice suivant (facture de décembre payée en janvier) attendent
   son ouverture.
3. **Contrôle** : résultat des exercices FEC égal à `expected.json`, pièces de chaque exercice saisi toutes
   chargées.
4. **Remplacement** : la base remplace l'ancienne d'un seul renommage ; l'instance `gaec-joulin` est mise à jour,
   le visiteur de la démo et le compte de service de Duke (`duke@demo.ekylibre.org`, expert-comptable, clé d'API
   `LYVRE_DEMO_SERVICE_KEY` recréée à l'identique) en sont membres. En cas d'échec, l'ancienne base reste.

L'état du dernier chargement est dans `<instance>/demo-load.json` (lu par `GET /api/v1/demo/status`), la version
chargée dans `<instance>/demo-version.json`.
"""
from __future__ import annotations

import calendar
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import tarfile
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

FORMAT = "lyvre-demo/2"
FORMATS = ("lyvre-demo/1", "lyvre-demo/2")   # le 1 tant que la dernière version publiée de demo-data l'utilise
SLUG = "gaec-joulin"
STAGING_SLUG = "gaec-joulin-chargement"
SERVICE_EMAIL = "duke@demo.ekylibre.org"
SERVICE_KEY_NAME = "Duke (demo.aiffel.org)"
TAG = re.compile(r"^[\w.-]{1,64}$")
PARIS = ZoneInfo("Europe/Paris")
# Colonnes de dates d'un FEC (AAAAMMJJ) : EcritureDate, PieceDate, DateLet, ValidDate.
FEC_DATE_COLUMNS = (3, 9, 14, 15)
CENT = Decimal("0.01")


class DemoLoadError(Exception):
    pass


# ------------------------------------------------------------------ réglages


def repo() -> str:
    return os.environ.get("LYVRE_DEMO_REPO") or "ekylibre/demo-data"


def cache_dir() -> Path:
    from flask import current_app
    return Path(os.environ.get("LYVRE_DEMO_CACHE_DIR") or Path(current_app.instance_path).parent / "demo-cache")


def service_key() -> str | None:
    return (os.environ.get("LYVRE_DEMO_SERVICE_KEY") or "").strip() or None


def state_path() -> Path:
    from flask import current_app
    return Path(current_app.instance_path) / "demo-load.json"


def version_path() -> Path:
    from flask import current_app
    return Path(current_app.instance_path) / "demo-version.json"


# ------------------------------------------------------------------ dates


def paris_today() -> date:
    return datetime.now(PARIS).date()


def delta_for(today: date, reference_year: int) -> int:
    return today.year - reference_year


def shift(day: date, delta: int) -> date:
    """Même jour, `delta` années plus tard ; le 29 février devient le 28 d'une année non bissextile."""
    year = day.year + delta
    if day.month == 2 and day.day == 29 and not calendar.isleap(year):
        return date(year, 2, 28)
    return day.replace(year=year)


@dataclass
class Clock:
    today: date
    delta: int

    def day(self, value: str) -> date:
        """Date (ou date d'un horodatage) décalée."""
        return shift(date.fromisoformat(value[:10]), self.delta)

    def iso(self, value: str) -> str:
        """Même forme que la source : date, ou horodatage dont l'heure et le fuseau sont gardés."""
        if "T" not in value:
            return self.day(value).isoformat()
        moment = datetime.fromisoformat(value)
        day = self.day(value)
        return moment.replace(year=day.year, month=day.month, day=day.day).isoformat()

    def past(self, value: str | None) -> bool:
        """Date décalée au plus aujourd'hui (une date absente n'est pas passée)."""
        return bool(value) and self.day(value) <= self.today


def shift_fec(text: str, delta: int) -> str:
    out = []
    for k, line in enumerate(text.splitlines()):
        if k == 0 or not line.strip():
            out.append(line)
            continue
        cols = line.split("\t")
        for c in FEC_DATE_COLUMNS:
            if c < len(cols) and re.fullmatch(r"\d{8}", cols[c].strip()):
                cols[c] = shift(datetime.strptime(cols[c].strip(), "%Y%m%d").date(), delta).strftime("%Y%m%d")
        out.append("\t".join(cols))
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ archive


@dataclass
class Bundle:
    root: Path              # dossier qui contient demo-data.yml
    ref: str
    version: str
    reference_year: int
    license: str

    @property
    def lyvre(self) -> Path:
        return self.root / "lyvre"

    def json(self, name: str):
        return json.loads((self.lyvre / name).read_text(encoding="utf-8"))


def read_bundle(root: Path, ref: str | None = None) -> Bundle:
    import yaml

    manifest_path = root / "demo-data.yml"
    if not manifest_path.is_file():
        raise DemoLoadError(f"{manifest_path} absent.")
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    part = (manifest.get("contents") or {}).get("lyvre") or {}
    fmt = str(part.get("format") or "")
    if fmt.split(".")[0] not in FORMATS:
        raise DemoLoadError(f"Format de la partie lyvre/ : {fmt or 'absent'}, {' ou '.join(FORMATS)} attendu.")
    hashes = part.get("sha256") or {}
    for name in ("profile.json", "expected.json"):
        if name not in hashes:
            raise DemoLoadError(f"lyvre/{name} absent du manifeste.")
    for name, expected in hashes.items():
        path = root / "lyvre" / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise DemoLoadError(f"lyvre/{name} : empreinte différente du manifeste.")
    return Bundle(root=root, ref=ref or str(root), version=str(manifest.get("version")),
                  reference_year=int(manifest.get("reference_year") or 2026),
                  license=str(manifest.get("license") or "CC-BY-SA-4.0"))


def _http():
    import requests
    session = requests.Session()
    session.headers["User-Agent"] = "lyvre-demo"
    return session


def resolve_ref(ref: str, http=None) -> str:
    if ref != "latest":
        return ref
    http = http or _http()
    resp = http.get(f"https://api.github.com/repos/{repo()}/releases/latest",
                    headers={"Accept": "application/vnd.github+json"}, timeout=30)
    if resp.status_code != 200:
        raise DemoLoadError(f"Dernière version de {repo()} introuvable (HTTP {resp.status_code}).")
    return str(resp.json()["tag_name"])


def fetch_bundle(ref: str = "latest", cache: Path | None = None, base_url: str | None = None, http=None) -> Bundle:
    """Archive de l'étiquette, extraite dans le cache (manifeste, lyvre/) ; sans réseau, la version en cache la
    plus récente pour `latest`."""
    cache = cache or cache_dir()
    try:
        tag = resolve_ref(ref, http)
    except Exception as exc:  # noqa: BLE001 — GitHub injoignable : repli sur le cache
        cached = sorted((p for p in cache.glob("*") if (p / "demo-data.yml").is_file()), key=lambda p: p.stat().st_mtime)
        if ref == "latest" and cached:
            return read_bundle(cached[-1], cached[-1].name)
        raise DemoLoadError(f"Version de la démo introuvable : {exc}") from None
    if not TAG.match(tag):
        raise DemoLoadError(f"Étiquette invalide : {tag!r}.")
    target = cache / tag
    if not (target / "demo-data.yml").is_file():
        http = http or _http()
        base = base_url or f"https://codeload.github.com/{repo()}/tar.gz/refs/tags"
        resp = http.get(f"{base}/{tag}", timeout=300)
        if resp.status_code != 200:
            raise DemoLoadError(f"Archive {repo()}@{tag} : HTTP {resp.status_code}.")
        staging = cache / f".{tag}.tmp"
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True)
        with tarfile.open(fileobj=io.BytesIO(resp.content), mode="r:gz") as archive:
            for member in archive.getmembers():
                parts = member.name.split("/", 1)   # premier dossier (« demo-data-<tag>/ ») retiré
                if len(parts) != 2 or not (parts[1] == "demo-data.yml" or parts[1].startswith(("lyvre/", "ref/"))):
                    continue
                member.name = parts[1]
                archive.extract(member, staging, filter="data")
        shutil.rmtree(target, ignore_errors=True)
        staging.rename(target)
    return read_bundle(target, tag)


# ------------------------------------------------------------------ état


def write_state(**fields) -> dict:
    path = state_path()
    state = read_state()
    state.update(fields)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)
    return state


def read_state() -> dict:
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "idle"}


def read_version() -> dict | None:
    try:
        return json.loads(version_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------ client de l'API


class Api:
    """Client de l'API JSON (`/api/v1`) avec la session et le jeton CSRF, comme la SPA (`scripts/demo_seed.py`)."""

    def __init__(self, app):
        from app import demo_altcha   # connexion sans preuve ALTCHA : client dans le processus
        self.client = demo_altcha.internal_client(app)
        self.csrf = ""

    def _token(self):
        if not self.csrf:
            page = self.client.get("/login").get_data(as_text=True)
            self.csrf = re.search(r'name="csrf-token" content="([^"]+)"', page).group(1)
        return self.csrf

    def call(self, method, path, body=None):
        resp = self.client.open(f"/api/v1{path}", method=method, json=body,
                                headers={"X-CSRFToken": self._token()} if method != "GET" else {})
        data = resp.get_json(silent=True) or {}
        if resp.status_code >= 400:
            raise DemoLoadError(f"{method} {path} → {resp.status_code} {json.dumps(data, ensure_ascii=False)[:400]}")
        return data

    def login(self, email, password):
        self.csrf = self.call("POST", "/session/login", {"email": email, "password": password})["csrf_token"]

    def use(self, instance_id):
        self.csrf = self.call("POST", "/session/instance", {"instance_id": instance_id})["csrf_token"]


def _cents(value) -> int:
    return int((Decimal(str(value)) * 100).to_integral_value())


# ------------------------------------------------------------------ pièces de l'exercice N


@dataclass
class Loaded:
    counts: dict = field(default_factory=dict)
    skipped: dict = field(default_factory=dict)   # pièces futures, écartées
    warnings: list = field(default_factory=list)

    def add(self, kind, n=1):
        self.counts[kind] = self.counts.get(kind, 0) + n

    def skip(self, kind, n=1):
        self.skipped[kind] = self.skipped.get(kind, 0) + n


class Pieces:
    """Saisie des pièces de N par l'API, dans l'instance de chargement."""

    def __init__(self, api: Api, bundle: Bundle, clock: Clock, instance, out: Loaded):
        self.api, self.bundle, self.clock, self.instance, self.out = api, bundle, clock, instance, out
        self.entities: dict[str, int] = {}
        self.products: dict[str, int] = {}
        self.accounts: dict[str, dict] = {}
        self.fit = 0
        self.folder = "n"                    # dossier de l'exercice saisi en cours (n1/, n/)
        self.year_end: date | None = None    # fin de cet exercice : un règlement plus tardif attend le suivant
        self.deferred: list = []

    def _defer(self, day: date, action) -> bool:
        """Règlement daté après l'exercice en cours : gardé pour après l'ouverture du suivant."""
        if self.year_end is not None and day > self.year_end:
            self.deferred.append(action)
            return True
        return False

    def run_deferred(self):
        actions, self.deferred = self.deferred, []
        for action in actions:
            action()

    def _json(self, name: str, default=None):
        path = self.bundle.lyvre / self.folder / name
        if default is not None and not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8"))

    # -- outils
    def account(self, code: str) -> dict:
        """Compte de détail du plan de l'instance : le code exact, sinon le premier qui commence par lui."""
        if code not in self.accounts:
            items = self.api.call("GET", f"/accounts?q={code}&limit=200")["results"]
            exact = [a for a in items if a["code"] == code]
            starts = sorted((a for a in items if a["code"].startswith(code)), key=lambda a: a["code"])
            if not exact and not starts:
                raise DemoLoadError(f"Compte {code} introuvable dans le plan agricole.")
            self.accounts[code] = (exact or starts)[0]
        return self.accounts[code]

    def journal(self, code: str) -> dict:
        for item in self.api.call("GET", "/journals").get("items", []):
            if item["code"] == code:
                return item
        return self.api.call("POST", "/journals", {"code": code, "label": code})["item"]

    def fiscal_year(self, day: date) -> dict:
        for item in self.api.call("GET", "/fiscal-years")["items"]:
            if item["start_date"] <= day.isoformat() <= item["end_date"]:
                return item
        raise DemoLoadError(f"Aucun exercice ne couvre le {day.isoformat()}.")

    def bank(self) -> dict:
        items = self.api.call("GET", "/bank-accounts")["items"]
        if items:
            return items[0]
        return self.api.call("POST", "/bank-accounts", {"label": "Crédit Agricole Charente-Maritime",
                                                        "account_id": self.account("512")["id"], "kind": "bank"})["item"]

    def bank_line(self, day: date, amount_cents: int, label: str) -> int:
        """Ligne de relevé (import OFX) : pas d'API d'écriture directe, un relevé vient d'un fichier ou de Qonto."""
        from flask import g
        from sqlalchemy import text

        self.fit += 1
        with g.tenant_engine.begin() as conn:
            conn.execute(text("INSERT INTO bank_transactions (bank_account_id, fitid, transaction_date, amount_cents, "
                              "label, reconciled, source, is_reversed) VALUES (:b, :f, :d, :a, :l, 0, 'ofx', 0)"),
                         {"b": self.bank()["id"], "f": f"DEMO-{self.fit:05d}", "d": day.isoformat(),
                          "a": amount_cents, "l": label[:200]})
            return conn.execute(text("SELECT max(id) FROM bank_transactions")).scalar()

    # -- étapes
    def organization(self, profile: dict):
        """Identité de la structure (mentions obligatoires des factures) et IBAN fictif des factures."""
        org = dict(profile.get("organization") or {})
        iban = org.pop("iban", None)
        if org:
            self.api.call("PUT", "/organization", org)
        if iban:
            self.api.call("PUT", "/billing-settings", {"iban": iban})

    def tiers(self):
        for e in self.bundle.json("n/entities.json"):
            kind = "CLIENT" if e.get("client") and not e.get("supplier") else (
                "FOURNISSEUR" if e.get("supplier") and not e.get("client") else "AUTRE")
            body = {"name": e["name"], "entity_type": kind,
                    "person_kind": "individual" if e.get("kind") == "person" else "company",
                    "address_line1": e.get("address") or "", "postal_code": e.get("postal_code") or "",
                    "city": e.get("city") or ""}
            if e.get("siren"):
                body["siren"] = e["siren"]
            self.entities[e["name"]] = self.api.call("POST", "/tiers", body)["item"]["id"]
            self.out.add("entities")

    def catalog(self):
        path = self.bundle.lyvre / "n" / "products.json"
        for p in json.loads(path.read_text(encoding="utf-8")) if path.exists() else []:
            item = self.api.call("POST", "/products", {
                "name": p["name"], "reference": p["article"], "kind": "sale", "sale_account_code": p["account"],
                "vat_rate": p["vat_rate"], "sale_price": p["unit_price"], "unit": p["unit"], "nature": "goods"})["item"]
            self.products[p["article"]] = item["id"]
            self.out.add("products")

    def _date_draft(self, sale_id: int, day: date, piece: dict):
        """Brouillon créé depuis les bons, daté du jour de la facture du jeu (et non d'aujourd'hui), au prix de la
        facture du jeu (et non à celui du catalogue : le prix des récoltes change d'une année à l'autre)."""
        from app.extensions import db
        from app.models import Sale
        from app.services import sale_entry

        sale = db.session.get(Sale, sale_id)
        sale.issue_date = day
        price = _cents(piece["lines"][0]["unit_price"])
        rate = int(Decimal(piece["lines"][0]["vat_rate"]) * 100)
        for line in sale.lines:
            line.unit_price_cents, line.vat_rate_bp = price, rate
        sale.vat_mode = sale_entry.vat_mode_for(day)
        if getattr(sale, "due_date", None) is not None:
            sale.due_date = day + timedelta(days=30)
        sale_entry.compute(sale)
        db.session.commit()

    def _settle_sale(self, sale_id: int, piece: dict):
        payment = piece.get("payment")
        if not payment or not self.clock.past(payment["date"]):
            return
        if self._defer(self.clock.day(payment["date"]), lambda: self._settle_sale(sale_id, piece)):
            return
        options = self.api.call("GET", f"/sales/{sale_id}/payment-options")
        due = options["due_cents"]
        if due != _cents(payment["amount"]):
            raise DemoLoadError(f"Vente {piece['ref']} : restant dû {due / 100:.2f} € dans Lyvre, "
                                f"{payment['amount']} € dans le jeu.")
        self.api.call("POST", f"/sales/{sale_id}/payments", {
            "amount": f"{due / 100:.2f}", "paid_on": self.clock.iso(payment["date"]),
            "bank_account_id": options["accounts"][0]["value"], "method": "transfer"})
        self.out.add("sale_payments")

    def sales(self):
        self.bank()   # compte bancaire des encaissements (créé au besoin)
        notes = {}
        for note in self._json("deliveries.json", []):
            if not self.clock.past(note["date"]):
                self.out.skip("deliveries")
                continue
            item = self.api.call("POST", "/delivery-notes", {
                "entity_id": self.entities[note["entity"]], "delivered_on": self.clock.iso(note["date"]),
                "lines": [{"product_id": self.products.get(line["article"]), "label": line["label"],
                           "quantity": str(line["quantity"]), "unit": line.get("unit") or ""}
                          for line in note["lines"]]})["item"]
            self.api.call("POST", f"/delivery-notes/{item['id']}/deliver")
            notes[note["id"]] = item["id"]
            self.out.add("deliveries")
        for piece in self._json("sales.json"):
            if not self.clock.past(piece["date"]):
                self.out.skip("sales")
                continue
            issue_date = self.clock.iso(piece["date"])
            if piece.get("deliveries"):
                ids = [notes[n] for n in piece["deliveries"] if n in notes]
                if len(ids) != len(piece["deliveries"]):
                    raise DemoLoadError(f"Vente {piece['ref']} : bons de livraison manquants.")
                sale_id = self.api.call("POST", "/delivery-notes/invoice", {"ids": ids})["item"]["id"]
                self._date_draft(sale_id, date.fromisoformat(issue_date), piece)
            else:
                sale_id = self.api.call("POST", "/sales", {
                    "entity_id": self.entities[piece["entity"]], "issue_date": issue_date,
                    "lines": [{"label": line["label"], "quantity": str(line["quantity"]),
                               "unit_price": line["unit_price"], "vat_rate": line["vat_rate"],
                               "account_code": line["account"], "unit": line.get("unit") or ""}
                              for line in piece["lines"]]})["item"]["id"]
            self.api.call("POST", f"/sales/{sale_id}/issue")
            self.out.add("sales")
            self._settle_sale(sale_id, piece)

    def purchases(self):
        assets_by_purchase = {a["purchase"]: a for a in self._json("assets.json") if a.get("purchase")}
        for piece in self._json("purchases.json"):
            if not self.clock.past(piece["date"]):
                self.out.skip("purchases")
                if piece["id"] in assets_by_purchase:
                    self.out.skip("assets")
                continue
            if any(str(line["account"]).startswith("2") for line in piece["lines"]):
                self._investment(piece, assets_by_purchase.get(piece["id"]))
                continue
            rows = []
            for line in piece["lines"]:
                # Arrondis du jeu (demodata.emit_lyvre) : HT de la ligne au centime, TVA calculée sur ce HT, au
                # demi supérieur ; sinon le total des lignes s'écarte d'un centime du TTC de la facture.
                untaxed = (Decimal(str(line["quantity"])) * Decimal(line["unit_price"])).quantize(CENT, ROUND_HALF_UP)
                rows.append({"account_code": line["account"], "label": line["label"], "untaxed": f"{untaxed}",
                             "vat_rate": line["vat_rate"],
                             "vat": f"{(untaxed * Decimal(line['vat_rate']) / 100).quantize(CENT, ROUND_HALF_UP)}"})
            body = {"entity_id": self.entities[piece["entity"]], "invoice_number": piece.get("invoice_number") or piece["ref"],
                    "issue_date": self.clock.iso(piece["date"]), "total": piece["total"], "untaxed": piece["untaxed"],
                    "tax": piece["tax"], "rows": rows, "confirm_duplicate": True}
            purchase_id = self.api.call("POST", "/purchases", body)["item"]["id"]
            self.out.add("purchases")
            self._pay_purchase(purchase_id, piece)

    def _pay_purchase(self, purchase_id: int, piece: dict):
        payment = piece.get("payment")
        if not payment or not self.clock.past(payment["date"]):
            return
        day = self.clock.day(payment["date"])
        if self._defer(day, lambda: self._pay_purchase(purchase_id, piece)):
            return
        txn = self.bank_line(day, -_cents(payment["amount"]),
                             f"PRLV {piece['entity']} {piece.get('invoice_number') or piece['ref']}")
        self.api.call("POST", f"/purchases/{purchase_id}/payments", {"bank_transaction_id": txn})
        self.out.add("purchase_payments")

    def _entry(self, journal: str, day: date, label: str, lines: list[tuple[str, int, int]]) -> dict:
        return self.api.call("POST", "/entries", {
            "fiscal_year_id": self.fiscal_year(day)["id"], "journal_id": self.journal(journal)["id"],
            "entry_date": day.isoformat(), "description": label,
            "lines": [{"account_id": self.account(code)["id"], "label": label, "debit_cents": debit,
                       "credit_cents": credit} for code, debit, credit in lines]})

    def _investment(self, piece: dict, asset: dict | None):
        """Facture d'investissement (compte 2x, hors module Achats) : écriture d'achat (2x, TVA sur
        immobilisations 44562, fournisseur 404), fiche d'immobilisation, règlement."""
        day = self.clock.day(piece["date"])
        label = f"{piece['entity']} {piece.get('invoice_number') or piece['ref']}"
        lines = [(line["account"], _cents(Decimal(str(line["quantity"])) * Decimal(line["unit_price"])), 0)
                 for line in piece["lines"]]
        tax, total = _cents(piece["tax"]), _cents(piece["total"])
        self._entry("AC", day, label, [*lines, *([("44562", tax, 0)] if tax else []), ("404", 0, total)])
        self.out.add("purchases")
        if asset is not None:
            in_service = self.clock.day(asset["in_service"])
            self.api.call("POST", "/assets", {
                "label": asset["label"], "account_id": self.account(asset["account"])["id"],
                "acquired_on": day.isoformat(),
                "in_service_date": in_service.isoformat() if in_service <= self.clock.today else None,
                "acquisition_cents": _cents(asset["amount"]), "method": asset["method"],
                "duration_months": int(asset["duration_years"]) * 12, "notes": f"Réf. {asset['code']}"})
            self.out.add("assets")
        self._pay_investment(piece, label, total)

    def _pay_investment(self, piece: dict, label: str, total: int):
        payment = piece.get("payment")
        if not payment or not self.clock.past(payment["date"]):
            return
        day = self.clock.day(payment["date"])
        if self._defer(day, lambda: self._pay_investment(piece, label, total)):
            return
        self._entry("BQ", day, f"Règlement {label}", [("404", total, 0), ("512", 0, total)])
        self.out.add("purchase_payments")

    def assets(self, opening: date):
        """Immobilisations antérieures au premier exercice saisi : fiche avec le cumul d'amortissements à la veille
        de son ouverture (déjà au bilan)."""
        for a in self._json("assets.json"):
            if a.get("purchase"):
                continue
            in_service = self.clock.iso(a["in_service"])
            prior = _cents(a.get("prior_depreciation") or 0)
            self.api.call("POST", "/assets", {
                "label": a["label"], "account_id": self.account(a["account"])["id"], "acquired_on": in_service,
                "in_service_date": in_service, "acquisition_cents": _cents(a["amount"]), "method": a["method"],
                "duration_months": int(a["duration_years"]) * 12, "prior_depreciation_cents": prior,
                "prior_as_of": (opening - timedelta(days=1)).isoformat() if prior else None,
                "notes": f"Réf. {a['code']}"})
            self.out.add("assets")

    def aids(self):
        """Dossiers d'aides : versement passé = écriture de banque puis dossier créé depuis cette écriture ;
        versement à venir = dossier seul, montant notifié."""
        from app.services import aids as aid_service

        schemes = {s["key"]: s for s in aid_service.schemes()}
        bq = self.journal("BQ")
        for a in self._json("aids.json"):
            scheme = schemes.get(a.get("scheme") or "other")
            if scheme is None:
                raise DemoLoadError(f"Aide {a['label']} : dispositif {a.get('scheme')!r} inconnu de Lyvre.")
            campaign = int(a["campaign"]) + self.clock.delta
            if self.clock.past(a["paid_on"]):
                day = self.clock.day(a["paid_on"])
                fy = self.fiscal_year(day)
                amount = _cents(a["amount"])
                entry = self.api.call("POST", "/entries", {
                    "fiscal_year_id": fy["id"], "journal_id": bq["id"], "entry_date": day.isoformat(),
                    "description": f"{a['entity']} {a['label']} {campaign}",
                    "lines": [{"account_id": self.account("512")["id"], "label": a["label"], "debit_cents": amount,
                               "credit_cents": 0},
                              {"account_id": self._aid_account(scheme)["id"], "label": a["label"],
                               "debit_cents": 0, "credit_cents": amount}]})
                lines = (entry.get("item") or entry).get("lines") or []
                credit = next((l["id"] for l in lines if l.get("credit_cents")), None)
                if credit is None:
                    raise DemoLoadError(f"Aide {a['label']} : écriture sans ligne de crédit.")
                self.api.call("POST", "/aids/from-ledger", {"line_ids": [credit], "scheme": scheme["key"],
                                                             "campaign": campaign, "label": a["label"]})
            else:
                self.api.call("POST", "/aids", {"scheme": scheme["key"], "campaign": campaign, "label": a["label"],
                                                "notified_cents": _cents(a["amount"])})
            self.out.add("aids")

    def _aid_account(self, scheme: dict) -> dict:
        """Compte du dispositif (7451…), créé sous son parent s'il manque au plan, comme le fait Lyvre."""
        from app.extensions import db
        from app.services import aids as aid_service

        account = aid_service.resolve_account(str(scheme["account"]), scheme["nature"], scheme)
        db.session.commit()
        return {"id": account.id, "code": account.code}

    def stock(self, previous_fy: dict):
        """Inventaire d'ouverture de l'exercice saisi = inventaire de clôture du précédent (cheptel, récoltes non
        vendues), quand le jeu le donne (au format 2, celui de N-2 est dans son FEC)."""
        from app.services.stock_inventory import UNIT_NAMES

        for s in self._json("stock.json", []):
            unit = UNIT_NAMES.get(s.get("unit") or "", UNIT_NAMES.get((s.get("unit") or "").lower(), "unit"))
            self.api.call("POST", f"/fiscal-years/{previous_fy['id']}/stock/lines", {
                "account_code": s["account"], "label": s["label"], "quantity": str(s["quantity"]),
                "unit": unit, "method": "actual", "unit_value_cents": _cents(s["unit_value"])})
            self.out.add("stock")

    def entries(self):
        journals: dict[str, dict] = {}
        for e in self._json("entries.json"):
            if not self.clock.past(e["date"]):
                self.out.skip("entries")
                continue
            day = self.clock.day(e["date"])
            jr = journals.setdefault(e["journal"], self.journal(e["journal"]))
            self.api.call("POST", "/entries", {
                "fiscal_year_id": self.fiscal_year(day)["id"], "journal_id": jr["id"], "entry_date": day.isoformat(),
                "description": e["label"],
                "lines": [{"account_id": self.account(l["account"])["id"], "label": e["label"],
                           "debit_cents": _cents(l["debit"]), "credit_cents": _cents(l["credit"])} for l in e["lines"]]})
            self.out.add("entries")


# ------------------------------------------------------------------ chargement


def _shifted_copy(bundle: Bundle, clock: Clock, target: Path) -> dict:
    """Profil et FEC décalés, écrits dans `target` (format des fixtures agri) ; renvoie le profil."""
    profile = bundle.json("profile.json")
    for fy in profile["fiscal_years"]:
        src = (bundle.lyvre / fy["file"]).read_text(encoding="utf-8")
        dst = target / fy["file"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(shift_fec(src, clock.delta), encoding="utf-8")
        for key in ("start", "end", "first_entry"):
            if fy.get(key):
                fy[key] = clock.iso(fy[key])
    for year in [*profile.get("entered_years", []), profile["current_year"]]:
        for key in ("start", "end"):
            year[key] = clock.iso(year[key])
    (target / "profile.json").write_text(json.dumps(profile, ensure_ascii=False), encoding="utf-8")
    return profile


def _check_fec(bundle: Bundle, profile: dict) -> None:
    """Résultat de chaque exercice importé = celui du FEC (`expected.json`)."""
    from sqlalchemy import text
    from flask import g

    expected = bundle.json("expected.json")
    with g.tenant_engine.connect() as conn:
        for fy in profile["fiscal_years"]:
            want = expected[fy["file"]]["result_cents"]
            got = conn.execute(text(
                "SELECT COALESCE(SUM(l.credit_cents - l.debit_cents), 0) FROM journal_lines l "
                "JOIN journal_entries e ON e.id = l.entry_id JOIN accounts a ON a.id = l.account_id "
                "JOIN fiscal_years f ON f.id = e.fiscal_year_id "
                "WHERE f.start_date = :start AND (a.code LIKE '6%' OR a.code LIKE '7%')"), {"start": fy["start"]}).scalar()
            if int(got) != int(want):
                raise DemoLoadError(f"{fy['file']} : résultat {int(got) / 100:.2f} € au lieu de {int(want) / 100:.2f} €.")


def _open_next_year(previous_id: int, entered: bool) -> None:
    """Exercice précédent clos (provisoirement), puis à-nouveaux de l'exercice suivant. Les étapes de clôture sont
    ignorées avec un motif : historique repris d'un FEC, ou exercice saisi par le chargement (dotations et
    inventaire passés juste avant). L'exercice N-2 importé au format 2 est déjà clos par l'import."""
    from app.extensions import db
    from app.models import FiscalYear
    from app.models.fiscal_year import FY_OPEN
    from app.services import closing

    previous = db.session.get(FiscalYear, previous_id)
    for fy in FiscalYear.query:   # GAEC au réel (profil `vat_regime`) : assujetti, TVA sur les débits (biens)
        fy.vat_liable, fy.vat_on_receipts = True, False
    db.session.flush()
    if previous.status == FY_OPEN:
        note = ("Exercice saisi par le chargement du jeu de démonstration." if entered
                else "Historique repris du jeu de démonstration (FEC).")
        for step in closing.decided_before_close():
            closing.set_step(previous, step, "skipped", note=note)
        closing.close_provisional(previous)
    closing.generate_opening(previous, create_next=True)
    for fy in FiscalYear.query:
        fy.vat_liable, fy.vat_on_receipts = True, False
    db.session.commit()


def _check_pieces(bundle: Bundle, by_folder: dict[str, Loaded]) -> None:
    expected = bundle.json("expected.json")
    for folder, got_out in by_folder.items():
        want = expected.get(folder) or {}
        for kind in ("sales", "purchases", "aids", "entries", "deliveries"):
            if kind in want:
                got = got_out.counts.get(kind, 0) + got_out.skipped.get(kind, 0)
                if got != want[kind]:
                    raise DemoLoadError(f"lyvre/{folder}/{kind}.json : {got} pièce(s) traitée(s), {want[kind]} attendue(s).")


def _entered_years(profile: dict) -> list[dict]:
    """Exercices saisis, dans l'ordre : `entered_years` (format 2) puis l'exercice en cours."""
    return [*profile.get("entered_years", []), {"dir": "n", **profile["current_year"]}]


def _diff(after: Loaded, before: Loaded) -> Loaded:
    out = Loaded()
    for kind, n in after.counts.items():
        out.counts[kind] = n - before.counts.get(kind, 0)
    for kind, n in after.skipped.items():
        out.skipped[kind] = n - before.skipped.get(kind, 0)
    return out


def _service_user(db, User):
    user = db.session.query(User).filter(User.email == SERVICE_EMAIL).first()
    if user is None:
        user = User(email=SERVICE_EMAIL, full_name="Duke (assistant de demo.aiffel.org)", is_admin=False, is_active=True)
        db.session.add(user)
    user.is_active = True
    password = secrets.token_urlsafe(24)   # jamais montré : sert à la seule session de chargement
    user.set_password(password)
    if hasattr(user, "must_change_password"):
        user.must_change_password = False
    db.session.flush()
    return user, password


def _visitor(db, User):
    from app import demo
    email = demo.credentials()["email"]
    return db.session.query(User).filter(User.email == email).first()


def _service_api_key(db, instance, user) -> bool:
    """Clé de Duke (`lyv_<public_id>_<secret>`) recréée à l'identique : seul le haché du secret est gardé."""
    from app.models import ApiKey
    from app.services import api_domains, api_keys

    token = service_key()
    parts = api_keys._split(token) if token else None
    if not parts:
        return False
    public_id, secret = parts
    db.session.query(ApiKey).filter(ApiKey.public_id == public_id).delete()
    now = datetime.utcnow()
    reads = list(api_domains.available(instance.chart))   # lecture de tous les domaines, aucune écriture
    db.session.add(ApiKey(public_id=public_id, secret_hash=api_keys._hash(secret), instance_id=instance.id,
                          user_id=user.id, name=SERVICE_KEY_NAME, read_domains=json.dumps(reads), write_domains="[]",
                          rate_per_minute=api_keys.MAX_RATE, creations_per_day=0,
                          expires_at=now + timedelta(days=api_keys.MAX_DAYS), created_at=now, created_by_id=user.id))
    return True


def _drop_staging(db, Instance, staging_slug: str = STAGING_SLUG) -> None:
    """Supprime l'instance de chargement et tout ce qui la cite dans la méta-base (adhésions, clés…).
    `query().delete()` ne déclenche pas les `ON DELETE CASCADE` (clés étrangères non appliquées par SQLite
    ici) : sans ce ménage, une adhésion orpheline reprend l'identifiant libéré au chargement suivant."""
    ids = [i for (i,) in db.session.query(Instance.id).filter_by(slug=staging_slug)]
    if not ids:
        return
    # Par les classes du modèle (et non des tables nues) : la requête part vers la méta-base (bind).
    for mapper in Instance.registry.mappers:
        table = mapper.local_table
        if table is Instance.__table__ or table.metadata is not Instance.metadata:
            continue
        for column in table.columns:
            if any(fk.column.table is Instance.__table__ for fk in column.foreign_keys):
                db.session.query(mapper.class_).filter(column.in_(ids)).delete(synchronize_session=False)
    db.session.query(Instance).filter(Instance.id.in_(ids)).delete(synchronize_session=False)


def load(ref: str | None = None, path: str | None = None, today: date | None = None, app=None,
         target: str | None = None) -> dict:
    """Charge le GAEC JOULIN ; renvoie le résumé (écrit aussi dans demo-version.json). Lève DemoLoadError.

    `target` (lot L4, jeu d'exemple d'une Instance cliente) : slug d'une Instance existante dont la base est
    remplacée par le jeu ; elle garde sa ligne, ses membres et ses accès, prend les pièces jointes du jeu et passe
    en `data_mode = sample`. Ni compte de service, ni clé, ni demo-version.json."""
    from flask import current_app

    app = app or current_app._get_current_object()
    with app.app_context():
        bundle = read_bundle(Path(path).resolve(), path) if path else fetch_bundle(ref or "latest")
        instance_dir = Path(app.instance_path)
    today = today or paris_today()
    clock = Clock(today=today, delta=delta_for(today, bundle.reference_year))
    tenants = instance_dir / "tenants"
    tenants.mkdir(parents=True, exist_ok=True)
    slug = target or SLUG
    staging_slug = f"{target}-chargement" if target else STAGING_SLUG
    final, part = tenants / f"{slug}.db", tenants / f"{slug}.db.part"
    part.unlink(missing_ok=True)
    out = Loaded()

    from app.extensions import db
    from app.models import Instance, InstanceMembership, User
    from app.models.instance_membership import ROLE_ACCOUNTANT, ROLE_ADMIN
    from app.services.instance_provisioning import provision_sqlite_database
    from app.tenant import clear_engine_cache, get_tenant_engine

    profile_src = bundle.json("profile.json")
    with app.app_context():
        provision_sqlite_database(f"sqlite:///{part}", chart=profile_src.get("chart") or "agri")
        _drop_staging(db, Instance, staging_slug)
        if target:
            from app.services.instance_provisioning import database_file_for_url
            client = db.session.query(Instance).filter_by(slug=target).one()
            final = database_file_for_url(client.database_url) or final
        staging = Instance(slug=staging_slug, label=f"{profile_src['label']} (chargement)", database_url=f"sqlite:///{part}",
                           chart=profile_src.get("chart") or "agri", bookkeeping="double", has_associates=True,
                           has_deliveries=True, is_active=True, integrations='{"enabled": [], "dismissed": []}')
        db.session.add(staging)
        user, password = _service_user(db, User)
        db.session.flush()
        db.session.add(InstanceMembership(user_id=user.id, instance_id=staging.id, role=ROLE_ADMIN))
        db.session.commit()
        staging_id = staging.id

    try:
        with tempfile.TemporaryDirectory(prefix="lyvre-demo-") as tmp:
            profile = _shifted_copy(bundle, clock, Path(tmp))
            # 1. Profil et historique (FEC) par les services, dans le contexte de l'instance de chargement.
            with app.test_request_context():
                from flask import g
                from scripts.agri_fixtures.load import load as load_fixture

                inst = db.session.get(Instance, staging_id)
                g.current_instance, g.tenant_engine = inst, get_tenant_engine(inst)
                loaded = load_fixture(Path(tmp))
                out.counts["fec_entries"] = sum(loaded.values())
                _check_fec(bundle, profile)
            # 2. Pièces de N par l'API, comme un utilisateur.
            api = Api(app)
            with app.app_context():
                api.login(SERVICE_EMAIL, password)
                api.use(staging_id)
            with app.test_request_context():
                from flask import g
                inst = db.session.get(Instance, staging_id)
                g.current_instance, g.tenant_engine = inst, get_tenant_engine(inst)
                pieces = Pieces(api, bundle, clock, inst, out)
                pieces.organization(profile)
                pieces.tiers()
                pieces.catalog()
                by_folder: dict[str, Loaded] = {}
                previous_entered = False
                for k, year in enumerate(_entered_years(profile)):
                    opening = date.fromisoformat(year["start"])
                    previous_fy = pieces.fiscal_year(opening - timedelta(days=1))
                    pieces.folder = year["dir"]
                    before = Loaded(counts=dict(out.counts), skipped=dict(out.skipped))
                    if k == 0:
                        pieces.assets(opening)   # registre repris au premier exercice saisi
                    if previous_fy["status"] == "open":
                        pieces.stock(previous_fy)
                    if previous_entered:
                        api.call("POST", f"/fiscal-years/{previous_fy['id']}/closing/depreciation")
                    _open_next_year(previous_fy["id"], entered=previous_entered)
                    pieces.year_end = date.fromisoformat(year["end"])
                    pieces.run_deferred()
                    pieces.sales()
                    pieces.purchases()
                    pieces.aids()
                    pieces.entries()
                    by_folder[year["dir"]] = _diff(out, before)
                    previous_entered = True
            _check_pieces(bundle, by_folder)
    except BaseException:
        with app.app_context():
            db.session.rollback()
            _drop_staging(db, Instance, staging_slug)
            db.session.commit()
            clear_engine_cache(staging_id)
            _discard_uploads(app, staging_slug)
        part.unlink(missing_ok=True)
        raise

    if target:
        return _install_target(app, target, staging_id, staging_slug, part, final, bundle, today, clock, out)

    # 3. Remplacement atomique et inscription dans la méta-base.
    with app.app_context():
        clear_engine_cache(staging_id)
        _drop_staging(db, Instance, staging_slug)
        db.session.commit()
        part.replace(final)
        instance = db.session.query(Instance).filter_by(slug=SLUG).first()
        if instance is None:
            instance = Instance(slug=SLUG, label=profile_src["label"], chart=profile_src.get("chart") or "agri",
                                bookkeeping="double", has_associates=True, has_deliveries=True, is_active=True,
                                database_url=f"sqlite:///{final}", integrations='{"enabled": [], "dismissed": []}')
            db.session.add(instance)
        instance.database_url, instance.has_deliveries, instance.is_active = f"sqlite:///{final}", True, True
        db.session.flush()
        clear_engine_cache(instance.id)
        user = db.session.query(User).filter(User.email == SERVICE_EMAIL).one()
        user.set_password(secrets.token_urlsafe(24))
        members = {m.user_id: m for m in db.session.query(InstanceMembership).filter_by(instance_id=instance.id)}
        wanted = {user.id: ROLE_ACCOUNTANT}
        visitor = _visitor(db, User)
        if visitor is not None:
            wanted[visitor.id] = ROLE_ADMIN    # comme les autres structures de la démo
        for user_id, role in wanted.items():
            if user_id in members:
                members[user_id].role = role
            else:
                db.session.add(InstanceMembership(user_id=user_id, instance_id=instance.id, role=role))
        key = _service_api_key(db, instance, user)
        db.session.commit()
        summary = {"version": bundle.version, "ref": bundle.ref, "license": bundle.license, "loaded_at": now_iso(),
                   "today": today.isoformat(), "delta": clock.delta, "instance": SLUG, "counts": out.counts,
                   "skipped": out.skipped, "service_key": key,
                   "accounts": [a for a in (visitor.email if visitor else None, SERVICE_EMAIL) if a]}
        tmp = version_path().with_suffix(".tmp")
        tmp.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(version_path())
    return summary


def _discard_uploads(app, slug: str) -> None:
    import shutil
    from app.services.attachments import uploads_dir_for
    with app.app_context():
        shutil.rmtree(uploads_dir_for(slug), ignore_errors=True)


def _install_target(app, target, staging_id, staging_slug, part, final, bundle, today, clock, out) -> dict:
    """Fin d'un chargement dans une Instance cliente : base et pièces jointes remplacées, ligne et membres gardés."""
    import shutil
    from app.extensions import db
    from app.models import Instance
    from app.services.attachments import uploads_dir_for
    from app.tenant import clear_engine_cache

    with app.app_context():
        clear_engine_cache(staging_id)
        _drop_staging(db, Instance, staging_slug)
        db.session.commit()
        instance = db.session.query(Instance).filter_by(slug=target).one()
        clear_engine_cache(instance.id)
        for suffix in ("-wal", "-shm", "-journal"):
            Path(f"{final}{suffix}").unlink(missing_ok=True)
        part.replace(final)
        src, dst = uploads_dir_for(staging_slug), uploads_dir_for(target)
        shutil.rmtree(dst, ignore_errors=True)
        if src.is_dir():
            src.replace(dst)
        instance.data_mode = "sample"
        db.session.commit()
        clear_engine_cache(instance.id)
    return {"version": bundle.version, "ref": bundle.ref, "loaded_at": now_iso(), "today": today.isoformat(),
            "delta": clock.delta, "instance": target, "counts": out.counts, "skipped": out.skipped}
