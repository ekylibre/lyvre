"""Provisioning pour la recette de billing : reprise d'une sauvegarde Ekylibre déposée par billing, assistant
Claude fourni par la plateforme (plafond mensuel en euros) et ses compteurs dans le relevé d'usage."""
import sqlite3
import time
import zipfile
from datetime import datetime

import pytest

from test_ekylibre_restore import _archive
from test_provisioning import auth, create, instance_of, papp, template_db, tenant_count  # noqa: F401

UPLOAD = "/api/v1/provisioning/uploads"
PRICES = {"claude-haiku-5-5": {"input": 10.0, "output": 50.0, "cache_write": 12.5, "cache_read": 1.0}}


def put(client, body: bytes, headers=None):
    return client.put(UPLOAD, data=body, content_type="application/zip",
                      headers=auth() if headers is None else headers)


def deposit(client, tmp_path) -> str:
    res = put(client, _archive(tmp_path, extras=True).read_bytes())
    assert res.status_code == 201, res.get_json()
    return res.get_json()["upload_id"]


def job(client, job_id):
    return client.get(f"/api/v1/provisioning/jobs/{job_id}", headers=auth()).get_json()


# --- Dépôt --------------------------------------------------------------------------------------

def test_upload_is_checked_and_kept_on_disk(papp, tmp_path):
    from app.provisioning import backup

    client = papp.test_client()
    assert put(client, b"x", headers={}).status_code == 401
    res = put(client, b"pas un zip")
    assert res.status_code == 422 and "illisible" in res.get_json()["detail"]
    empty = tmp_path / "vide.zip"
    with zipfile.ZipFile(empty, "w") as zf:
        zf.writestr("lisez-moi.txt", "rien")
    assert put(client, empty.read_bytes()).status_code == 422
    upload_id = deposit(client, tmp_path)
    with papp.app_context():
        assert backup.upload_path(upload_id).is_file()
        assert not list(backup.uploads_root().glob("*.part"))
        with pytest.raises(backup.BackupError):
            backup.upload_path("../../etc/passwd")


def test_orphan_uploads_are_removed_after_48_hours(papp, tmp_path):
    from app.provisioning import backup

    client = papp.test_client()
    upload_id = deposit(client, tmp_path)
    with papp.app_context():
        assert backup.purge_orphans(time.time() + 47 * 3600) == 0
        assert backup.purge_orphans(time.time() + 49 * 3600) == 1
        assert not backup.upload_path(upload_id).exists()


# --- Reprise ------------------------------------------------------------------------------------

def test_account_created_with_a_restored_backup(papp, tmp_path):
    from app.provisioning import backup

    client = papp.test_client()
    upload_id = deposit(client, tmp_path)
    farm_id, res = create(client, restore={"upload_id": upload_id})
    assert res.status_code == 202, res.get_json()
    body = res.get_json()
    assert body["external_id"] == farm_id and res.headers["Location"].endswith(body["restore_job_id"])
    done = job(client, body["restore_job_id"])
    assert done["state"] == "done", done
    assert done["result"]["outcome"] == "imported" and done["result"]["stats"]["purchases"] == 1
    inst = instance_of(farm_id)
    assert inst.data_mode == "real" and tenant_count(inst, "journal_entries") > 0
    with papp.app_context():
        assert not backup.upload_path(upload_id).exists()
    again = create(client, farm_id=farm_id, restore={"upload_id": upload_id})[1]
    assert again.status_code == 202 and again.get_json()["restore_job_id"] == body["restore_job_id"]
    assert client.post(f"/api/v1/provisioning/accounts/{farm_id}/restore", json={},
                       headers=auth()).status_code == 409                      # données réelles : plus de reprise


def test_restore_validation(papp):
    client = papp.test_client()
    assert create(client, restore={"upload_id": "0" * 32})[1].status_code == 409       # dépôt inconnu
    assert create(client, restore={"upload_id": "x"})[1].status_code == 400
    res = create(client, restore={"upload_id": "0" * 32}, **{"import": {"url": "https://x"}})[1]
    assert res.status_code == 400


def test_blocked_restore_keeps_the_archive_and_can_be_retried(papp, tmp_path, monkeypatch):
    from app.services.ekylibre import restore

    reasons = ["Instance en comptabilité simplifiée."]
    original = restore.blockers
    monkeypatch.setattr(restore, "blockers", lambda: list(reasons) or original())
    client = papp.test_client()
    upload_id = deposit(client, tmp_path)
    farm_id, res = create(client, restore={"upload_id": upload_id})
    blocked = job(client, res.get_json()["restore_job_id"])
    assert blocked["state"] == "done" and blocked["result"] == {
        "outcome": "blocked", "blocking": 1, "checks": ["Instance en comptabilité simplifiée."]}
    assert instance_of(farm_id).data_mode == "empty"
    reasons.clear()
    retried = client.post(f"/api/v1/provisioning/accounts/{farm_id}/restore", json={}, headers=auth())
    assert retried.status_code == 202
    assert job(client, retried.get_json()["job_id"])["result"]["outcome"] == "imported"


# --- Assistant de la plateforme -----------------------------------------------------------------

def _assistant(client, farm_id, body):
    return client.patch(f"/api/v1/provisioning/accounts/{farm_id}/assistant", json=body, headers=auth())


def _messages(inst, rows):
    """rows : (role, kind, model, input, output, created_at, user_id)."""
    from app.services.instance_provisioning import database_file_for_url
    conn = sqlite3.connect(str(database_file_for_url(inst.database_url)))
    try:
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        for role, kind, model, tin, tout, created, user_id in rows:
            cur = conn.execute("INSERT INTO assistant_conversations (user_id, title, created_at, updated_at) "
                               "VALUES (?, 't', ?, ?)", (user_id, now, now))
            conn.execute("INSERT INTO assistant_messages (conversation_id, role, content_json, kind, model, "
                         "input_tokens, output_tokens, cache_read_tokens, cache_creation_tokens, created_at) "
                         "VALUES (?, ?, '[]', ?, ?, ?, ?, 0, 0, ?)",
                         (cur.lastrowid, role, kind, model, tin, tout, created))
        conn.commit()
    finally:
        conn.close()


def test_assistant_settings_validation_and_quota_patch(papp):
    client = papp.test_client()
    farm_id, _ = create(client)
    assert _assistant(client, farm_id, {"platform": "oui"}).status_code == 400
    assert _assistant(client, farm_id, {"platform": True, "monthly_cap_cents": 0, "prices": PRICES}).status_code == 400
    assert _assistant(client, farm_id, {"platform": True, "monthly_cap_cents": 500, "prices": {}}).status_code == 400
    bad = {"claude-haiku-5-5": {**PRICES["claude-haiku-5-5"], "output": -1}}
    assert _assistant(client, farm_id, {"platform": True, "monthly_cap_cents": 500, "prices": bad}).status_code == 400
    res = _assistant(client, farm_id, {"platform": True, "monthly_cap_cents": 500, "prices": PRICES,
                                       "prices_version": "2026-12-15"})
    assert res.status_code == 200
    assert res.get_json() == {"platform": True, "monthly_cap_cents": 500, "prices_version": "2026-12-15",
                              "key_available": False}
    url = f"/api/v1/provisioning/accounts/{farm_id}"
    client.patch(url, json={"quotas": {"users": 5}}, headers=auth())                # le réglage reste
    got = client.get(f"{url}/assistant", headers=auth()).get_json()
    assert got["platform"] is True and got["monthly_cap_cents"] == 500
    assert _assistant(client, farm_id, {"platform": False}).get_json() == {"platform": False}


def _enter(inst):
    """Instance courante ; le contexte d'application des tests est partagé : caches de `g` vidés."""
    from flask import g

    from app.extensions import db
    from app.provisioning import backup
    db.session.expire_all()
    g.pop("_platform_assistant", None)
    g.pop("_ext_config_cache", None)
    backup._select(inst)


def test_platform_key_cap_and_usage_counters(papp):
    from app.provisioning import assistant as platform
    from app.services import external_config

    papp.config["ASSISTANT_PLATFORM_API_KEY"] = "cle-de-la-plateforme"
    client = papp.test_client()
    farm_id, _ = create(client)
    other_id, _ = create(client, email="autre@ferme.test")
    inst, other = instance_of(farm_id), instance_of(other_id)
    this_month = datetime.utcnow().replace(day=1, hour=1).strftime("%Y-%m-%d %H:%M:%S")
    _messages(inst, [("user", "text", None, 0, 0, this_month, 7),
                     ("assistant", "text", "claude-haiku-5-5", 1_000_000, 0, this_month, 7),      # 10 c
                     ("user", "text", None, 0, 0, "2020-01-01 10:00:00", 8),
                     ("assistant", "text", "claude-haiku-5-5", 0, 1_000_000, "2020-01-01 10:00:00", 8)])  # 50 c

    with papp.test_request_context():
        _enter(inst)
        assert external_config.get("assistant", "api_key") is None            # pas encore activé
        assert not platform.cap_reached()

    _assistant(client, farm_id, {"platform": True, "monthly_cap_cents": 10, "prices": PRICES})
    with papp.test_request_context():
        _enter(inst)
        assert external_config.get("assistant", "api_key") == "cle-de-la-plateforme"
        assert external_config.source("assistant", "api_key") == "platform"
        assert external_config.is_enabled("assistant")
        assert platform.cap_reached()                                           # 10 c sur 10 c
        assert platform.month_view() == {"cap_cents": 10, "cost_cents": 10.0}
    with papp.test_request_context():
        _enter(other)
        assert external_config.get("assistant", "api_key") is None              # autre ferme : pas de clé

    counters = client.get(f"/api/v1/provisioning/accounts/{farm_id}/usage", headers=auth()).get_json()["counters"]
    assert counters["assistant_messages_total"] == 2 and counters["assistant_messages_month"] == 1
    assert counters["assistant_input_tokens_total"] == 1_000_000
    assert counters["assistant_output_tokens_total"] == 1_000_000
    assert counters["assistant_cost_cents_total"] == 60.0 and counters["assistant_cost_cents_month"] == 10.0
    assert counters["assistant_users_30d"] == 1 and counters["assistant_cap_cents"] == 10
    other = client.get(f"/api/v1/provisioning/accounts/{other_id}/usage", headers=auth()).get_json()["counters"]
    assert other["assistant_cap_cents"] == 0 and other["assistant_cost_cents_total"] == 0


def test_unknown_model_is_priced_at_the_highest_rate():
    from app.provisioning import assistant as platform

    prices = {**PRICES, "claude-opus-5-5": {"input": 400.0, "output": 2000.0, "cache_write": 500, "cache_read": 40}}
    assert platform.cost_cents(prices, [("modele-inconnu", 0, 1_000_000, 0, 0)]) == 2000.0
    assert platform.cost_cents({}, [("claude-haiku-5-5", 5, 5, 0, 0)]) == 0.0


def test_assistant_refuses_questions_once_the_cap_is_reached(monkeypatch):
    from app.provisioning import assistant as platform
    from app.services.assistant import loop

    monkeypatch.setattr(loop, "quota_left", lambda: None)
    monkeypatch.setattr(platform, "cap_reached", lambda today=None: True)
    events = list(loop.ask(object(), "Bonjour", None, None, False))
    assert events == [{"type": "error", "message": loop.PLATFORM_CAP_REACHED}]
