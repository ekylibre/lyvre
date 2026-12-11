"""Format des fiches de doc/support/ (documentation utilisateur indexée par l'agent de support)."""
import re
from pathlib import Path

import pytest
import yaml

SUPPORT = Path(__file__).resolve().parent.parent / "doc" / "support"
REQUIRED = {"id", "titre", "produit", "mots_cles", "statut", "verifie_le"}
STATUTS = {"brouillon", "publie"}
STRUCTURES = {"asso", "sci", "agri", "societe"}
FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def _fiches():
    # Les README des sous-dossiers sont des sommaires, sans en-tête.
    return sorted(p for p in SUPPORT.rglob("*.md") if not (p.name == "README.md" and p.parent != SUPPORT))


def _header(path):
    m = FRONT.match(path.read_text(encoding="utf-8"))
    assert m, f"{path}: en-tête YAML absent"
    return yaml.safe_load(m.group(1)), path.read_text(encoding="utf-8")[m.end():]


@pytest.mark.parametrize("path", _fiches(), ids=lambda p: str(p.relative_to(SUPPORT)))
def test_fiche_format(path):
    meta, body = _header(path)
    assert REQUIRED <= meta.keys(), f"champs manquants : {REQUIRED - meta.keys()}"
    assert re.fullmatch(r"LY-\d{2}", meta["id"])
    assert meta["produit"] == "lyvre"
    assert meta["statut"] in STATUTS
    assert isinstance(meta["mots_cles"], list) and meta["mots_cles"]
    assert set(meta.get("structures") or []) <= STRUCTURES
    assert body.lstrip().startswith("## Résumé"), "la fiche commence par ## Résumé"
    if path.name != "README.md":
        assert path.name.startswith(meta["id"] + "-"), "nom de fichier = id + titre court"


def test_ids_uniques():
    ids = [_header(p)[0]["id"] for p in _fiches()]
    assert len(ids) == len(set(ids)), sorted(i for i in ids if ids.count(i) > 1)
