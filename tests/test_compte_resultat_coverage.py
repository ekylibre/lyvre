"""Chaque compte de charges ou de produits tombe dans une ligne, et une seule, du compte de résultat de chaque
référentiel : sinon le résultat du compte de résultat diffère de celui du bilan (comptes 12, 6 et 7)."""
import pytest

from app.services.reports import CDR_SECTIONS, IMPOTS_BENEFICES, PARTICIPATION
from seed_accounts import load_chart

# Comptes absents des plans livrés mais repris d'autres logiciels (Ekylibre : 791, 796, 797).
IMPORTED = ["791", "796", "797", "6000001", "7000001"]


def _lines(chart):
    lines = [(key, prefixes, exclude) for _s, _m, rows in CDR_SECTIONS[chart] for key, _l, prefixes, exclude in rows
             if not key.startswith("dont_")]
    return lines + [("participation", *PARTICIPATION), ("impots", *IMPOTS_BENEFICES)]


@pytest.mark.parametrize("chart", sorted(CDR_SECTIONS))
def test_every_class_6_7_account_has_exactly_one_line(chart):
    codes = {a["code"] for a in load_chart(chart) if a["code"][0] in "67" and not a["is_header"]} | set(IMPORTED)
    lines = _lines(chart)
    wrong = {}
    for code in sorted(codes):
        hits = [key for key, prefixes, exclude in lines
                if any(code.startswith(p) for p in prefixes) and not any(code.startswith(x) for x in exclude)]
        if len(hits) != 1:
            wrong[code] = hits
    assert wrong == {}
