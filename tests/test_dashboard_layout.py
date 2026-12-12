"""Tableau de bord paramétrable, lot TB1 (claudedocs/design_tableau_de_bord_parametrable.md) : défauts par
référentiel et rôle, filtrage des cellules indisponibles (C-3), validation, tableau illisible, livreur, 404 sur un
type indisponible (NFR-5), et mêmes valeurs que l'ancien `GET /dashboard` (supprimé avec lui au lot TB5)."""
import json

import pytest

from app.extensions import db
from app.models import Instance, UserSettings
from app.services.dashboard import catalog, layout
from app.services.dashboard.catalog import Context

from test_deliveries import admin  # noqa: F401  (fixture du lot L1)
from test_deliveries_l4 import _driver


def _types(board):
    return [c["type"] for c in board["cells"]]


def _instance():
    return db.session.query(Instance).filter_by(slug="test").one()


def _set(**fields):
    inst = _instance()
    for key, value in fields.items():
        setattr(inst, key, value)
    db.session.commit()


# ------------------------------------------------------------------ défauts et filtrage

def test_definitive_defaults():
    """Lot TB5 (design § 6.1) : un défaut par référentiel, réduit aux cellules disponibles."""
    farm = Context(chart="agri", bookkeeping="double", role="admin", has_bank_accounts=True)
    board = layout.default_layout(farm)
    assert _types(board) == ["todo", "agenda_week", "bank_balance", "result", "overdue", "vat_due", "chart_bank",
                             "chart_result"]
    assert [c["size"] for c in board["cells"][:4]] == ["large", "medium", "small", "small"]     # récit 1
    # Sans compte bancaire ni partie double : trésorerie et TVA omises.
    bare = Context(chart="agri", bookkeeping="simple", role="accountant")
    assert "bank_balance" not in _types(layout.default_layout(bare)) and "vat_due" not in _types(layout.default_layout(bare))
    asso = Context(chart="asso", bookkeeping="double", role="treasurer", integrations=frozenset({"odoo"}),
                   has_bank_accounts=True)
    assert _types(layout.default_layout(asso)) == ["todo", "bank_balance", "result", "members", "odoo_sales", "budget",
                                                   "chart_result"]
    for chart in ("sci", "societe", None):
        ctx = Context(chart=chart, bookkeeping="double", role="admin", has_bank_accounts=True)
        assert _types(layout.default_layout(ctx)) == ["todo", "bank_balance", "result", "invoiced", "overdue",
                                                      "chart_result", "chart_bank"]
    assert all(c["id"] for c in board["cells"]) and len({c["id"] for c in board["cells"]}) == len(board["cells"])


def test_unavailable_cells_filtered():
    """C-3 : intégration désactivée ou cellule retirée du catalogue : la cellule disparaît, le reste demeure."""
    stored = {"version": 1, "cells": [
        {"id": "a", "type": "odoo_sales", "size": "small", "settings": {}},
        {"id": "b", "type": "retired_cell", "size": "small", "settings": {}},
        {"id": "c", "type": "result", "size": "large", "settings": {}},     # taille non permise → défaut du type
    ]}
    ctx = Context(chart="sci", bookkeeping="double", role="admin", integrations=frozenset())
    board, is_default = layout.for_user(ctx, stored)
    assert not is_default
    assert board["cells"] == [{"id": "c", "type": "result", "size": "small", "settings": {}}]


@pytest.mark.parametrize("stored", ["pas du json", {"version": 99, "cells": []}, {"cells": "x"}, [1, 2]])
def test_unreadable_layout_gives_default(stored, caplog):
    ctx = Context(chart="asso", bookkeeping="double", role="admin")
    board, is_default = layout.for_user(ctx, stored)
    assert is_default and board == layout.default_layout(ctx)
    assert "illisible" in caplog.text


def test_validation():
    ctx = Context(chart="asso", bookkeeping="double", role="admin")
    ok = layout.validate({"version": 1, "cells": [{"id": "x", "type": "result", "size": "medium"}]}, ctx)
    assert ok == {"version": 1, "cells": [{"id": "x", "type": "result", "size": "medium", "settings": {}}]}
    with pytest.raises(layout.LayoutError) as err:
        layout.validate({"version": 1, "cells": [
            {"id": "a", "type": "agenda_week"},                       # agricole seulement
            {"id": "b", "type": "result", "size": "large"},
            {"id": "c", "type": "todo", "settings": {"x": 1}},
            {"id": "c", "type": "chart_bank"},
        ]}, ctx)
    assert set(err.value.fields) == {"cells[0].type", "cells[1].size", "cells[2].settings", "cells[3].id"}
    too_many = {"version": 1, "cells": [{"id": f"c{i}", "type": "result"} for i in range(31)]}
    with pytest.raises(layout.LayoutError, match="30 cellules"):
        layout.validate(too_many, ctx)
    with pytest.raises(layout.LayoutError, match="volumineux"):
        layout.validate({"version": 1, "cells": [{"id": "a", "type": "result", "pad": "x" * 9000}]}, ctx)


def test_delivery_role_gets_deliveries_only():
    ctx = Context(chart="agri", bookkeeping="double", role="delivery", has_deliveries=True)
    assert [t.key for t in catalog.available_types(ctx)] == ["deliveries_todo"]
    assert _types(layout.default_layout(ctx)) == ["deliveries_todo"]


def test_accountant_todo_without_write_signals():
    ctx = Context(chart="asso", bookkeeping="double", role="accountant")
    assert not ctx.write and "todo" in [t.key for t in catalog.available_types(ctx)]


# ------------------------------------------------------------------ API

def test_layout_api_default_then_stored(admin):
    body = admin.get("/api/v1/dashboard/layout").get_json()
    assert body["is_default"] and body["meta"]["fiscal_year"]["label"] == "An"
    keys = {c["key"] for c in body["catalog"]}
    assert "deliveries_todo" in keys and "agenda_week" not in keys       # asso avec module Livraisons
    from app.models import User
    user = User.query.filter_by(email="admin@example.org").one()
    db.session.add(UserSettings(user_id=user.id, user_email=user.email, dashboard=json.dumps(
        {"version": 1, "cells": [{"id": "z", "type": "chart_bank", "size": "large", "settings": {}}]})))
    db.session.commit()
    body = admin.get("/api/v1/dashboard/layout").get_json()
    assert not body["is_default"] and _types(body["layout"]) == ["chart_bank"]


def test_unavailable_cell_is_404(admin):
    """NFR-5 : un type indisponible (référentiel, intégration, inconnu) n'est jamais servi."""
    assert admin.get("/api/v1/dashboard/cells/agenda_week").status_code == 404
    assert admin.get("/api/v1/dashboard/cells/nope").status_code == 404
    _set(integrations='{"enabled": [], "dismissed": []}')
    assert admin.get("/api/v1/dashboard/cells/odoo_sales").status_code == 404
    _set(chart="agri")
    assert admin.get("/api/v1/dashboard/cells/agenda_week").status_code == 200


def test_delivery_driver_sees_only_deliveries(app, admin):
    driver = _driver(app)
    body = driver.get("/api/v1/dashboard/layout").get_json()
    assert [c["key"] for c in body["catalog"]] == ["deliveries_todo"]
    assert driver.get("/api/v1/dashboard/cells/result").status_code == 404
    assert driver.get("/api/v1/dashboard/cells/deliveries_todo").status_code == 200


def test_no_fiscal_year(app, login_as):
    client = login_as(is_admin=True)
    body = client.get("/api/v1/dashboard/layout").get_json()
    assert body["meta"]["fiscal_year"] is None and body["layout"]["cells"]
    assert client.get("/api/v1/dashboard/cells/result").get_json() == {"data": None, "link": "/reports/"}


# ------------------------------------------------------------------ lot TB2 : enregistrer, revenir au défaut

BOARD = {"version": 1, "cells": [{"id": "a", "type": "chart_bank", "size": "large", "settings": {}},
                                 {"id": "b", "type": "result", "size": "medium", "settings": {}}]}


def test_put_then_get_returns_the_same_board(admin):
    resp = admin.put("/api/v1/dashboard/layout", json={"layout": BOARD})
    assert resp.status_code == 200 and resp.get_json() == {"layout": BOARD, "is_default": False}
    body = admin.get("/api/v1/dashboard/layout").get_json()
    assert body["layout"] == BOARD and not body["is_default"]


def test_put_refuses_unavailable_type_and_bad_size(admin):
    bad = {"version": 1, "cells": [{"id": "a", "type": "agenda_week", "size": "medium"},   # agricole seulement
                                   {"id": "b", "type": "invoiced", "size": "large"}]}       # petite seulement
    resp = admin.put("/api/v1/dashboard/layout", json={"layout": bad})
    assert resp.status_code == 422
    fields = resp.get_json()["error"]["fields"]
    assert set(fields) == {"cells[0].type", "cells[1].size"}
    assert admin.get("/api/v1/dashboard/layout").get_json()["is_default"]               # rien d'enregistré


def test_put_refuses_unknown_setting(admin):
    bad = {"version": 1, "cells": [{"id": "a", "type": "result", "size": "small", "settings": {"x": 1}}]}
    resp = admin.put("/api/v1/dashboard/layout", json=bad)
    assert resp.status_code == 422 and "cells[0].settings" in resp.get_json()["error"]["fields"]


def test_delete_returns_to_default(admin):
    admin.put("/api/v1/dashboard/layout", json={"layout": BOARD})
    resp = admin.delete("/api/v1/dashboard/layout")
    assert resp.status_code == 200 and resp.get_json()["is_default"]
    body = admin.get("/api/v1/dashboard/layout").get_json()
    assert body["is_default"] and _types(body["layout"])[0] == "todo"


def test_accountant_may_arrange_his_board(app, login_as):
    """Lecture seule : disposer son tableau n'écrit rien dans les comptes."""
    client = login_as(role="accountant")
    assert client.put("/api/v1/dashboard/layout", json={"layout": BOARD}).status_code == 200
    assert client.delete("/api/v1/dashboard/layout").status_code == 200


def test_settings_schema_validation():
    kind = catalog.CellType("x", "indicators", "X", "", ("small",), "small", lambda *a: None, settings_schema={
        "period": {"label": "Période", "kind": "choice", "choices": [{"value": "fy", "label": "Exercice"}]},
        "bank_account_id": {"label": "Compte", "kind": "option", "source": "bank_accounts"}})
    assert layout.settings_problem(kind, {"period": "fy", "bank_account_id": 3}) is None
    assert layout.settings_problem(kind, {"period": None}) is None
    assert layout.settings_problem(kind, {"period": "rolling"})
    assert layout.settings_problem(kind, {"bank_account_id": True})
    assert layout.settings_problem(kind, {"nope": 1})
    assert layout.parse_settings(kind, {"bank_account_id": "3", "period": "fy", "other": "x"}) == {
        "bank_account_id": 3, "period": "fy"}
    assert layout.parse_settings(kind, {"period": "rolling"}) == {}


def test_settings_options_lists(admin):
    body = admin.get("/api/v1/dashboard/settings-options").get_json()
    assert set(body) == {"bank_accounts", "loans", "activities", "campaigns", "calculators"}
    assert body["activities"] == [] and body["calculators"] == []          # association : ni activités ni calculettes
    _set(chart="agri")
    tools = admin.get("/api/v1/dashboard/settings-options").get_json()["calculators"]
    assert tools and {"value", "label", "group"} <= set(tools[0])


def test_api_key_cannot_touch_the_board():
    from app.services.api_domains import MODULE_DOMAINS
    assert MODULE_DOMAINS["dashboard"] is None


def test_each_structure_keeps_its_own_board(app, login_as, tmp_path):
    """Récit 4 : l'expert-comptable de deux structures a un tableau différent dans chacune (base de chaque structure)."""
    from sqlalchemy import create_engine

    from app.models import InstanceMembership, User
    client = login_as(role="accountant")
    a = _instance()
    b = Instance(slug="b", label="B", database_url=f"sqlite:///{tmp_path / 'b.db'}", chart="sci")
    db.session.add(b)
    db.session.flush()
    db.metadata.create_all(create_engine(b.database_url))
    user = db.session.query(User).filter_by(email="user@example.org").one()
    db.session.add(InstanceMembership(user_id=user.id, instance_id=b.id, role="accountant"))
    db.session.commit()
    board = {"version": 1, "cells": [{"id": "a", "type": "result", "size": "medium", "settings": {}}]}
    assert client.put("/api/v1/dashboard/layout", json={"layout": board}).status_code == 200
    with client.session_transaction() as sess:
        sess["instance_id"] = b.id
    other = client.get("/api/v1/dashboard/layout").get_json()
    assert other["is_default"] and _types(other["layout"])[0] == "todo"
    with client.session_transaction() as sess:
        sess["instance_id"] = a.id
    assert client.get("/api/v1/dashboard/layout").get_json()["layout"] == board
