"""Réglages par utilisateur dans la base de la structure (lot TB1, design § 3.1) : règle de reconnaissance après une
restauration ou un transfert, enregistrement, suppression au retrait de l'accès, présence dans la sauvegarde."""
import json
import sqlite3
import zipfile
from types import SimpleNamespace

from app.extensions import db
from app.models import UserSettings
from app.services import user_settings


def _user(uid, email):
    return SimpleNamespace(id=uid, email=email)


def _row(uid, email, cells="me"):
    row = UserSettings(user_id=uid, user_email=email, dashboard=json.dumps({"version": 1, "cells": [], "who": cells}))
    db.session.add(row)
    db.session.commit()
    return row


def test_same_id_and_email_is_used(instance):
    _row(7, "Anne@Ferme.example")
    row = user_settings.find(_user(7, "anne@ferme.example"))
    assert user_settings.read(row, "dashboard")["who"] == "me"


def test_email_only_reattaches(instance):
    """Restauration sur une autre plateforme : même personne (courriel), autre `user_id` → reprise et réattachée."""
    _row(3, "anne@ferme.example")
    row = user_settings.find(_user(12, "ANNE@ferme.example"))
    assert row is not None and row.user_id == 12
    assert db.session.query(UserSettings).filter_by(user_id=3).count() == 0


def test_same_id_other_email_is_never_read(instance):
    """Même `user_id` mais autre courriel : c'est une autre personne, ses réglages ne sont jamais montrés."""
    _row(5, "bruno@autre.example", cells="bruno")
    assert user_settings.find(_user(5, "anne@ferme.example")) is None
    assert user_settings.read(user_settings.find(_user(5, "anne@ferme.example")), "dashboard") is None
    # Premier enregistrement : la ligne de l'autre personne est remplacée.
    user_settings.save(_user(5, "anne@ferme.example"), dashboard={"version": 1, "cells": []})
    rows = db.session.query(UserSettings).all()
    assert [(r.user_id, r.user_email) for r in rows] == [(5, "anne@ferme.example")]
    assert "bruno" not in rows[0].dashboard


def test_email_match_takes_over_foreign_id(instance):
    """La personne reconnue au courriel prend son `user_id` ; la ligne étrangère qui l'occupait est retirée."""
    _row(5, "bruno@autre.example", cells="bruno")
    _row(9, "anne@ferme.example", cells="anne")
    row = user_settings.find(_user(5, "anne@ferme.example"))
    assert row.user_id == 5 and json.loads(row.dashboard)["who"] == "anne"
    assert db.session.query(UserSettings).count() == 1


def test_save_and_reset(instance):
    anne = _user(4, "anne@ferme.example")
    user_settings.save(anne, dashboard={"version": 1, "cells": [{"id": "a"}]}, nav_favorites=["agenda"])
    row = user_settings.find(anne)
    assert user_settings.read(row, "nav_favorites") == ["agenda"]
    assert user_settings.read(row, "calculator_inputs") == {}
    user_settings.save(anne, dashboard=None)
    assert user_settings.read(user_settings.find(anne), "dashboard") is None


def test_unreadable_json_gives_default(instance, caplog):
    db.session.add(UserSettings(user_id=1, user_email="a@b.example", nav_favorites="{oops"))
    db.session.commit()
    assert user_settings.read(user_settings.find(_user(1, "a@b.example")), "nav_favorites") == []
    assert "illisible" in caplog.text


def test_removed_member_settings_deleted(app, login_as):
    admin = login_as(is_admin=True)
    from app.models import InstanceMembership, User
    from flask import g
    user = User(email="tresorier@example.org")
    user.set_password("x")
    db.session.add(user)
    db.session.flush()
    db.session.add(InstanceMembership(user_id=user.id, instance_id=g.current_instance.id, role="treasurer"))
    db.session.commit()
    _row(user.id, user.email)
    resp = admin.delete(f"/api/v1/access/members/{user.id}")
    assert resp.status_code == 200, resp.get_json()
    assert db.session.query(UserSettings).filter_by(user_id=user.id).count() == 0


def test_backup_contains_user_settings(app, tmp_path, monkeypatch, instance):
    """La table suit la structure : elle est dans la sauvegarde .zip (réglages restaurés avec la structure)."""
    from app.services import instance_backup as ib
    _row(2, "anne@ferme.example")
    monkeypatch.setattr(app, "instance_path", str(tmp_path))
    path = ib.create_backup(instance)
    with zipfile.ZipFile(path) as z:
        (tmp_path / "copy.db").write_bytes(z.read("database.db"))
    conn = sqlite3.connect(tmp_path / "copy.db")
    try:
        assert conn.execute("SELECT user_email FROM user_settings").fetchall() == [("anne@ferme.example",)]
    finally:
        conn.close()


def test_default_value_is_never_shared(app):
    """Lot TB4 : modifier la valeur par défaut rendue ne change pas celle du prochain lecteur."""
    first = user_settings.read(None, "calculator_inputs")
    first["x"] = 1
    assert user_settings.read(None, "calculator_inputs") == {}
