"""Tests du builder de navigation piloté par le plan comptable."""

from app.menu_config import MENUS, build_nav


def _labels(nav):
    return [m["label"] for m in nav]


def test_common_menus_shared_by_both_charts():
    asso = _labels(build_nav("asso", is_admin=True))
    sci = _labels(build_nav("sci", is_admin=True))
    for label in ("Tableau de bord", "Compta", "Banque", "Tiers", "Imports/Exports", "Configuration"):
        assert label in asso
        assert label in sci


def test_asso_only_menus_hidden_for_sci():
    sci = {m["key"]: m for m in build_nav("sci", is_admin=True)}
    assert "odoo" not in sci
    assert "indicateurs" not in sci
    tiers_items = [i.get("key") for i in sci["tiers"]["items"]]
    assert "members" not in tiers_items
    assert "work_times" not in tiers_items
    banque_items = [i.get("key") for i in sci["banque"]["items"]]
    assert "payouts" not in banque_items
    assert not sci["banque"]["items"][-1].get("divider")
    imports_items = [i.get("key") for i in sci["imports"]["items"]]
    assert imports_items == ["ofx", "reprise", "ekylibre"]  # import de tonnages (associations) masqué


def test_asso_keeps_all_menus():
    asso = {m["key"]: m for m in build_nav("asso", is_admin=True, features={"odoo", "stancer"})}
    assert {"odoo", "indicateurs"} <= asso.keys()
    assert "payouts" in [i.get("key") for i in asso["banque"]["items"]]
    assert "members" in [i.get("key") for i in asso["tiers"]["items"]]


def test_integration_menus_follow_the_switch_not_the_structure():
    """Odoo et Versements Stancer : affichés si l'intégration est activée, quelle que soit la structure."""
    for chart in ("asso", "sci"):
        off = {m["key"]: m for m in build_nav(chart, is_admin=True)}
        assert "odoo" not in off and "payouts" not in [i.get("key") for i in off["banque"]["items"]]
        assert not off["banque"]["items"][-1].get("divider")
        on = {m["key"]: m for m in build_nav(chart, is_admin=True, features={"odoo", "stancer"})}
        assert "odoo" in on and "payouts" in [i.get("key") for i in on["banque"]["items"]]


def test_admin_only_menu_hidden_for_non_admin():
    nav = build_nav("asso", is_admin=False)
    assert "Configuration" not in _labels(nav)


def test_admin_only_item_hidden_for_non_admin():
    nav = {m["key"]: m for m in build_nav("asso", is_admin=False)}
    imports_items = [i["label"] for i in nav["imports"]["items"]]
    assert "Import de tonnages" not in imports_items
    assert "Fichier OFX" in imports_items


def test_admin_only_item_visible_for_admin():
    nav = {m["key"]: m for m in build_nav("asso", is_admin=True)}
    imports_items = [i["label"] for i in nav["imports"]["items"]]
    assert "Import de tonnages" in imports_items


def test_unknown_chart_falls_back_to_default():
    assert _labels(build_nav(None, is_admin=True)) == _labels(build_nav("asso", is_admin=True))


def test_no_orphan_or_consecutive_dividers():
    for menu in build_nav("asso", is_admin=True):
        items = menu.get("items")
        if not items:
            continue
        assert not items[0].get("divider"), f"séparateur en tête: {menu['label']}"
        assert not items[-1].get("divider"), f"séparateur en fin: {menu['label']}"
        for prev, cur in zip(items, items[1:]):
            assert not (prev.get("divider") and cur.get("divider"))


def test_chart_only_menu_is_filtered():
    # Simule un menu réservé à un plan comptable en restreignant à la volée.
    compta = next(m for m in MENUS if m["key"] == "compta")
    original = compta["charts"]
    try:
        compta["charts"] = ["sci"]
        assert "Compta" not in _labels(build_nav("asso", is_admin=True))
        assert "Compta" in _labels(build_nav("sci", is_admin=True))
    finally:
        compta["charts"] = original


# ---------------------------------------------------------------- lot NV1 (claudedocs/design_navigation.md)

def _keys(items):
    return [i.get("key") for i in items if not i.get("divider")]


def test_every_endpoint_is_a_spa_route():
    import json
    from pathlib import Path

    from app.menu_config import endpoints
    routes = {r["endpoint"] for r in json.loads((Path(__file__).parents[1] / "app" / "spa_routes.json").read_text())["routes"]}
    missing = [e for e in endpoints() if e not in routes]
    assert missing == []


def test_farm_compta_has_three_submenus_and_gestion_menu():
    nav = {m["key"]: m for m in build_nav("agri", is_admin=True, features={"vat_returns"})}
    compta = {i["key"]: i for i in nav["compta"]["items"] if not i.get("divider")}
    assert _keys(nav["compta"]["items"]) == ["entries", "editions", "fixed_and_stock", "tax_social",
                                             "accounting_settings"]
    assert compta["entries"]["also"] == ["lettering.index"]              # lot NV2 : onglet
    assert compta["editions"]["endpoint"] == "reports.index" and "reports.sig" in compta["editions"]["also"]  # NV3
    assert _keys(compta["fixed_and_stock"]["items"]) == ["assets", "loans", "stock"]
    assert "vat_returns" in _keys(compta["tax_social"]["items"]) and "msa" in _keys(compta["tax_social"]["items"])
    assert _keys(nav["gestion"]["items"]) == ["projects", "budgets", "budget_tracking", "agenda", "activities",
                                              "analytic", "activity_margins"]
    sales = {i["key"]: i for i in nav["sales"]["items"] if not i.get("divider")}
    assert _keys(sales["cooperatives"]["items"]) == ["sales_self_billed", "sales_coop_statements"]
    assert "rent_indices" not in sales and sales["leases"]["also"] == ["rent_indices.index"]
    assert list(nav)[:4] == ["dashboard", "compta", "gestion", "banque"]


def test_single_entry_submenu_collapses_and_empty_one_disappears():
    nav = {m["key"]: m for m in build_nav("asso", is_admin=True)}
    keys = _keys(nav["compta"]["items"])
    assert "fixed_and_stock" in keys and "assets" not in keys          # immobilisations et emprunts (F7a)
    assert "tax_social" not in keys and "vat_returns" not in keys      # TVA désactivée : sous-menu vide
    with_vat = {m["key"]: m for m in build_nav("asso", is_admin=True, features={"vat_returns"})}
    assert "vat_returns" in _keys(with_vat["compta"]["items"])         # une seule entrée : remontée
    assert _keys(nav["gestion"]["items"]) == ["projects", "budgets", "budget_tracking"]
    assert "cooperatives" not in _keys(nav["sales"]["items"])


def test_top_level_menus_have_icons():
    assert all(m.get("icon") for m in MENUS)


def test_session_nav_is_nested_with_icons(app, login_as):
    client = login_as(role="admin")
    nav = {m["key"]: m for m in client.get("/api/v1/session").get_json()["nav"]}
    compta = {i.get("key"): i for i in nav["compta"]["items"]}
    assert nav["compta"]["icon"] == "calculator" and compta["entries"]["url"].endswith("/entries/")
    editions = compta["editions"]
    assert editions["url"].endswith("/reports/") and editions["also_urls"][-1].endswith("/reports/annexe")  # lots NV3, C, E, F
    assert compta["entries"]["also_urls"] == ["/lettering/"]


def test_every_icon_is_in_the_frontend_table():
    import re
    from pathlib import Path
    table = (Path(__file__).parents[1] / "frontend" / "src" / "app" / "navIcons.tsx").read_text()
    known = set(re.findall(r'"([a-z0-9-]+)":', table)) | set(re.findall(r"\b([a-z]+): [A-Z]", table))

    def icons(entries):
        for e in entries:
            if e.get("icon"):
                yield e["icon"]
            yield from icons(e.get("items", []))
    from app.api.reports import EDITIONS  # cartes de la page des éditions (lot NV3)
    assert sorted((set(icons(MENUS)) | {icon for _, _, icon, _, _ in EDITIONS}) - known) == []


def test_tools_menu_only_where_a_calculator_applies():
    """Pas de menu Outils menant à une page vide (association, SCI, société : aucune calculette)."""
    from app.services.calculators import charts_covered
    assert charts_covered() == {"agri"}
    for chart in ("asso", "sci", "societe", "agri"):
        features = {"calculators"} if chart in charts_covered() else set()
        nav = {m["key"]: m for m in build_nav(chart, is_admin=True, features=features)}
        assert ("tools" in nav) is (chart == "agri"), chart


def test_session_hides_tools_for_an_association(app, login_as):
    client = login_as(role="admin")  # instance de test : plan asso
    assert "tools" not in {m["key"] for m in client.get("/api/v1/session").get_json()["nav"]}


# ---------------------------------------------------------------- lot NV4 (claudedocs/design_navigation.md § 5)
def _generated_pictograms():
    import re
    from pathlib import Path
    text = (Path(__file__).parents[1] / "frontend" / "src" / "components" / "pictograms.generated.ts").read_text()
    return set(re.findall(r'^  "([a-z-]+)": \{', text, re.M))


def test_every_entry_has_an_icon_and_pictograms_exist():
    pictos = _generated_pictograms()

    def walk(entries):
        for e in entries:
            if e.get("divider"):
                continue
            assert e.get("icon"), e["key"]
            assert e.get("pictogram") is None or e["pictogram"] in pictos, e["key"]
            walk(e.get("items", []))
    walk(MENUS)


def test_tool_categories_have_a_tile():
    import re
    from pathlib import Path

    from app.services.calculators import CATEGORIES
    table = (Path(__file__).parents[1] / "frontend" / "src" / "app" / "navIcons.tsx").read_text()
    block = table[table.index("TOOL_CATEGORY_ICONS"):]
    tiles = dict(re.findall(r"(\w+): \{ (?:icon|pictogram): \"([a-z-]+)\" \}", block))
    assert set(CATEGORIES) <= set(tiles)
    assert {"cow", "wheat", "tractor"} <= _generated_pictograms()


# ---------------------------------------------------------------- lot MN1 (design_tableau_de_bord_parametrable.md § 6.2)
from app.menu_config import ESSENTIALS, essential_keys, link_keys  # noqa: E402


def _essentials(chart, bookkeeping="double", is_admin=True, features=()):
    return essential_keys(build_nav(chart, is_admin=is_admin, bookkeeping=bookkeeping, features=features), chart)


def test_farm_essentials_double_entry():
    assert _essentials("agri") == ["dashboard", "entries", "banque", "sales", "purchases", "agenda", "editions", "documents"]


def test_farm_essentials_simple_bookkeeping():
    """Comptabilité simplifiée : « Recettes et dépenses » et « États » ; ni achats ni ventes (partie double)."""
    assert _essentials("agri", bookkeeping="simple") == [
        "dashboard", "simple_operations", "banque", "agenda", "simple_reports", "documents"]


def test_other_structures_essentials():
    assert _essentials("asso") == ["dashboard", "entries", "banque", "sales", "purchases", "members", "editions", "documents"]
    assert _essentials("sci") == ["dashboard", "entries", "banque", "leases", "purchases", "editions", "documents"]
    assert _essentials("societe") == ["dashboard", "entries", "banque", "sales", "purchases", "editions", "documents"]


def test_absent_key_is_ignored():
    """Une clé absente de l'arbre filtré (option, rôle) n'apparaît pas : les filtres restent seuls juges."""
    nav = [m for m in build_nav("agri", is_admin=True) if m["key"] != "documents"]
    assert "documents" not in essential_keys(nav, "agri")


def test_every_essential_key_exists_in_menus():
    known = set()

    def walk(entries):
        for e in entries:
            if e.get("key"):
                known.add(e["key"])
            walk(e.get("items", []))
    walk(MENUS)
    for chart, specs in ESSENTIALS.items():
        for spec in specs:
            assert set(spec.split("|")) <= known, (chart, spec)


def test_configuration_is_never_essential():
    assert "configuration" not in _essentials("agri", is_admin=True)


def test_link_keys_are_pages_only():
    keys = link_keys(build_nav("agri", is_admin=True))
    assert {"entries", "agenda", "dashboard", "documents"} <= keys
    assert not {"compta", "banque", "sales"} & keys        # menus : non épinglables


def test_session_has_essentials_and_favorites(app, login_as):
    body = login_as(role="treasurer").get("/api/v1/session").get_json()
    assert body["nav_essential"][:3] == ["dashboard", "entries", "banque"] and "configuration" not in body["nav_essential"]
    assert body["nav_favorites"] == []


def test_put_favorites_roundtrip_and_cleaning(app, login_as):
    client = login_as(role="treasurer")
    resp = client.put("/api/v1/me/nav-favorites", json={"nav_favorites": ["loans", "assets", "loans"]})
    assert resp.status_code == 200 and resp.get_json()["nav_favorites"] == ["loans", "assets"]
    assert client.get("/api/v1/session").get_json()["nav_favorites"] == ["loans", "assets"]


def test_put_favorites_refuses_unknown_or_hidden_keys(app, login_as):
    client = login_as(role="treasurer")
    for keys in (["nope"], ["banque"], ["organization"]):   # inconnue, menu entier, Configuration (admin seulement)
        resp = client.put("/api/v1/me/nav-favorites", json={"nav_favorites": keys})
        assert resp.status_code == 422, keys
        assert "nav_favorites" in resp.get_json()["error"]["fields"]
    assert client.put("/api/v1/me/nav-favorites", json={"nav_favorites": "loans"}).status_code == 422


def test_accountant_may_pin_favorites(app, login_as):
    """Lecture seule : les favoris sont un réglage personnel, pas une écriture comptable."""
    client = login_as(role="accountant")
    assert client.put("/api/v1/me/nav-favorites", json={"nav_favorites": ["loans"]}).status_code == 200


def test_favorites_are_per_structure(app, login_as):
    """Récit 4 : les favoris sont rangés dans la base de la structure (une autre structure ne les voit pas)."""
    from app.models import UserSettings
    from app.extensions import db
    client = login_as(role="treasurer")
    client.put("/api/v1/me/nav-favorites", json={"nav_favorites": ["loans"]})
    rows = db.session.query(UserSettings).all()
    import json as _json
    assert [_json.loads(r.nav_favorites) for r in rows] == [["loans"]]


def test_hidden_favorite_is_dropped_from_session(app, login_as):
    """Un favori devenu invisible (option désactivée, droit retiré) disparaît du menu sans erreur."""
    import json as _json

    from app.extensions import db
    from app.models import UserSettings, User
    client = login_as(role="treasurer")
    user = db.session.query(User).filter_by(email="user@example.org").one()
    db.session.add(UserSettings(user_id=user.id, user_email=user.email, nav_favorites=_json.dumps(["loans", "organization"])))
    db.session.commit()
    assert client.get("/api/v1/session").get_json()["nav_favorites"] == ["loans"]


def test_delivery_role_has_no_essential_menu(app, login_as):
    client = login_as(role="delivery")
    body = client.get("/api/v1/session").get_json()
    assert body["nav_essential"] is None and body["nav_favorites"] == []
    assert client.put("/api/v1/me/nav-favorites", json={"nav_favorites": []}).status_code == 403


def test_calculators_are_menu_entries_for_a_farm():
    """Récit 5 : « Révision d'un fermage » se trouve dans l'arbre complet (Toutes les fonctions, Ctrl+K) et s'épingle."""
    nav = {m["key"]: m for m in build_nav("agri", is_admin=True, features={"calculators"})}
    tools = nav["tools"]["items"]
    assert tools[0]["key"] == "calculators" and tools[0]["label"] == "Toutes les calculettes"
    labels = {e["label"]: e for g in tools[1:] for e in g["items"]}
    fermage = labels["Révision d'un fermage ou d'un loyer"]
    assert fermage["key"].startswith("calc:") and fermage["endpoint"] == "tools.calculator"
    assert fermage["key"] in link_keys(list(nav.values()))


def test_pin_a_calculator(app, login_as):
    from app.models import Instance
    from app.extensions import db
    client = login_as(role="treasurer")
    db.session.query(Instance).filter_by(slug="test").update({"chart": "agri"})
    db.session.commit()
    nav = {m["key"]: m for m in client.get("/api/v1/session").get_json()["nav"]}
    entry = next(e for g in nav["tools"]["items"][1:] for e in g["items"] if e["label"].startswith("Révision d'un fermage"))
    assert entry["url"].startswith("/outils/")
    resp = client.put("/api/v1/me/nav-favorites", json={"nav_favorites": [entry["key"]]})
    assert resp.status_code == 200 and resp.get_json()["nav_favorites"] == [entry["key"]]
