"""Pièces en masse, appariées aux écritures par `PieceRef` (issue #3, claudedocs/besoins_microba_partie_double_pieces.md
§ PA).

- **Lecture** : fichiers déposés un par un ou dans des archives zip (dossiers aplatis, fichiers cachés et `__MACOSX`
  ignorés, au plus ``MAX_FILES`` fichiers de 10 Mo).
- **Appariement** (PA1, PA4) : nom du fichier sans l'extension, comparé à la référence de pièce (`PieceRef`, devenue
  `JournalEntry.reference`) **seule**, casse et espaces de bord ignorés. Sans correspondance, un suffixe `-N` est
  retiré (`F123-2.pdf` → `F123`) : plusieurs fichiers vont ainsi à la même écriture.
- **Statuts** : `matched` (une écriture), `ambiguous` (plusieurs : à choisir), `orphan` (aucune : à rattacher à la
  main ou à laisser), `duplicate` (déjà joint à cette écriture), `invalid` (type ou taille refusés).
- **Dépôt groupé** (PA2) en deux temps : `prepare` met les fichiers en attente (jetons du service `attachments`) et
  rend le plan ; `attach` rattache ce que l'utilisateur a confirmé. Rien n'est rattaché avant confirmation.
- **Archive « FEC + pièces »** (PA1) : `split_archive` sépare le FEC des pièces ; `attach_to_fiscal_year` rattache,
  après l'import, les pièces appariées sans ambiguïté.
"""
from __future__ import annotations

import hashlib
import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from app.extensions import db
from app.models import EntryAttachment, FiscalYear, JournalEntry
from app.models.entry_attachment import SOURCE_BULK, SOURCE_FEC_ARCHIVE
from app.services import attachments, entry_attachments

MAX_FILES = 30000
FEC_SUFFIXES = (".txt", ".csv", ".fec", ".tsv")
_SUFFIX = re.compile(r"^(.*?)[-_ ]\d+$")


class MatchingError(ValueError):
    def __init__(self, message, field=None, status=422):
        super().__init__(message)
        self.message, self.field, self.status = message, field, status


@dataclass
class Upload:
    name: str
    body: bytes


def normalize(text: str | None) -> str:
    return (text or "").strip().casefold()


# ------------------------------------------------------------------ lecture des fichiers et des archives

def _members(archive: zipfile.ZipFile, problems: list[str]):
    for info in archive.infolist():
        path = PurePosixPath(info.filename)
        if info.is_dir() or "__MACOSX" in path.parts or path.name.startswith("."):
            continue
        if info.file_size > attachments.MAX_SIZE and not path.name.lower().endswith(FEC_SUFFIXES):
            problems.append(f"{path.name} : fichier trop volumineux (maximum {attachments.MAX_SIZE // (1024 * 1024)} Mo).")
            continue
        yield Upload(path.name, archive.read(info))


def expand(uploads: list[Upload]) -> tuple[list[Upload], list[str]]:
    """Fichiers déposés, archives zip dépliées ; (fichiers, anomalies)."""
    files, problems = [], []
    for item in uploads:
        if item.name.lower().endswith(".zip") or item.body[:4] == b"PK\x03\x04":
            try:
                with zipfile.ZipFile(io.BytesIO(item.body)) as archive:
                    files.extend(_members(archive, problems))
            except zipfile.BadZipFile:
                problems.append(f"{item.name} : archive zip illisible.")
        else:
            files.append(item)
        if len(files) > MAX_FILES:
            raise MatchingError(f"Plus de {MAX_FILES} fichiers : déposez-les en plusieurs fois.", "files")
    return files, problems


def is_archive(name: str, body: bytes) -> bool:
    return name.lower().endswith(".zip") or body[:4] == b"PK\x03\x04"


def split_archive(body: bytes) -> tuple[Upload, list[Upload]]:
    """Archive « FEC + pièces » : (FEC, pièces). Un seul FEC attendu (texte, `.txt`, `.csv`…)."""
    files, problems = expand([Upload("archive.zip", body)])
    if problems and not files:
        raise MatchingError(problems[0], "file")
    fecs = [f for f in files if f.name.lower().endswith(FEC_SUFFIXES)]
    if len(fecs) != 1:
        raise MatchingError("L'archive doit contenir un seul FEC (fichier .txt ou .csv) et les pièces "
                            f"(PDF, JPEG, PNG) : {len(fecs)} FEC trouvé(s).", "file")
    return fecs[0], [f for f in files if f is not fecs[0]]


# ------------------------------------------------------------------ appariement

def index(references) -> dict[str, list]:
    """{référence normalisée : [clés]} à partir de paires (référence, clé)."""
    out: dict[str, list] = {}
    for reference, key in references:
        ref = normalize(reference)
        if ref:
            out.setdefault(ref, []).append(key)
    return out


def candidates_for(name: str, by_ref: dict[str, list]) -> list:
    """Clés des écritures dont la référence est le nom du fichier (sans extension), ou ce nom sans suffixe `-N`."""
    stem = normalize(Path(name).stem)
    if stem in by_ref:
        return by_ref[stem]
    found = _SUFFIX.match(stem)
    if found and normalize(found.group(1)) in by_ref:
        return by_ref[normalize(found.group(1))]
    return []


def _fy_index(fy: FiscalYear) -> dict[str, list]:
    rows = db.session.query(JournalEntry.reference, JournalEntry.id).filter(JournalEntry.fiscal_year_id == fy.id)
    return index(rows)


def _entry_payload(entry: JournalEntry) -> dict:
    return {"id": entry.id, "reference": entry.reference, "entry_date": entry.entry_date.isoformat(),
            "journal": entry.journal.code, "description": entry.description or "",
            "total_debit_cents": entry.total_debit}


def _already(entry_id: int, digest: str) -> bool:
    return EntryAttachment.query.filter_by(entry_id=entry_id, sha256=digest, removed_at=None).first() is not None


def prepare(fy: FiscalYear, uploads: list[Upload]) -> dict:
    """Dépôt groupé, premier temps (PA2) : fichiers en attente et plan d'appariement ; rien n'est rattaché."""
    files, problems = expand(uploads)
    if not files:
        raise MatchingError(problems[0] if problems else "Aucun fichier.", "files")
    by_ref = _fy_index(fy)
    items = []
    for f in files:
        item = {"name": f.name, "size": len(f.body), "token": None, "status": "orphan", "entry_id": None,
                "candidates": [], "message": None}
        try:
            item["token"] = attachments.stage_bytes(f.body, f.name)
        except attachments.AttachmentError as exc:
            items.append({**item, "status": "invalid", "message": str(exc)})
            continue
        entries = [db.session.get(JournalEntry, i) for i in candidates_for(f.name, by_ref)]
        item["candidates"] = [_entry_payload(e) for e in entries]
        if len(entries) == 1:
            digest = hashlib.sha256(f.body).hexdigest()
            item.update(status="duplicate" if _already(entries[0].id, digest) else "matched", entry_id=entries[0].id)
        elif entries:
            item["status"] = "ambiguous"
        items.append(item)
    counts = {s: sum(1 for i in items if i["status"] == s)
              for s in ("matched", "ambiguous", "orphan", "duplicate", "invalid")}
    return {"fiscal_year": {"id": fy.id, "label": fy.label}, "items": items, "counts": counts,
            "problems": problems[:50]}


def attach(choices: list[dict], user_id: int | None) -> dict:
    """Dépôt groupé, second temps : `[{token, entry_id}]` confirmés ; une pièce déjà jointe est ignorée. Commit."""
    attached, skipped, errors = 0, 0, []
    for choice in choices:
        token, entry_id = choice.get("token"), choice.get("entry_id")
        if not isinstance(entry_id, int):
            continue
        entry = db.session.get(JournalEntry, entry_id)
        if entry is None:
            errors.append(f"Écriture {entry_id} introuvable.")
            continue
        try:
            path, meta = attachments.staged(str(token or ""))
            entry_attachments.add(entry, path.read_bytes(), meta["name"], user_id, source=SOURCE_BULK)
            attached += 1
        except attachments.AttachmentError as exc:
            errors.append(str(exc))
        except entry_attachments.EntryAttachmentError as exc:
            if exc.status == 409:
                skipped += 1
            else:
                errors.append(exc.message)
    db.session.commit()
    return {"attached": attached, "skipped": skipped, "errors": errors[:50]}


# ------------------------------------------------------------------ archive « FEC + pièces » de la reprise

def preview(entries, pieces: list[Upload]) -> dict:
    """Analyse d'une archive : appariement des pièces aux `PieceRef` du FEC, avant import (PA1)."""
    by_ref = index((e.piece, f"{e.journal}{e.number}") for e in entries)
    matched, ambiguous, orphans = 0, [], []
    for f in pieces:
        keys = candidates_for(f.name, by_ref)
        if len(keys) == 1:
            matched += 1
        elif keys:
            ambiguous.append(f.name)
        else:
            orphans.append(f.name)
    return {"files": len(pieces), "matched": matched, "ambiguous": ambiguous[:200], "orphans": orphans[:200],
            "ambiguous_count": len(ambiguous), "orphans_count": len(orphans)}


def attach_to_fiscal_year(fy: FiscalYear, pieces: list[Upload], user_id: int | None) -> dict:
    """Après l'import d'une archive : rattache les pièces appariées à une seule écriture ; commit."""
    by_ref = _fy_index(fy)
    attached, left, errors = 0, [], []
    for f in pieces:
        ids = candidates_for(f.name, by_ref)
        if len(ids) != 1:
            left.append(f.name)
            continue
        try:
            entry_attachments.add(db.session.get(JournalEntry, ids[0]), f.body, f.name, user_id,
                                  source=SOURCE_FEC_ARCHIVE)
            attached += 1
        except entry_attachments.EntryAttachmentError as exc:
            errors.append(exc.message)
    db.session.commit()
    return {"attached": attached, "left": left[:200], "left_count": len(left), "errors": errors[:50]}
