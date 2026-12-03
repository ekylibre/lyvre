"""Commandes `flask …` d'exploitation (lancées par le serveur, hors requête).

- `flask agenda send-weekly [--date AAAA-MM-JJ] [--dry-run]` : résumé du lundi de l'échéancier aux abonnés des
  exploitations (lot AG9a.d) ; une ligne par envoi sur la sortie ; à planifier chaque lundi à 7 h
  (`doc/agenda.md`).
- `flask demo load [--ref TAG] [--path DOSSIER] [--today AAAA-MM-JJ]` : démo unifiée GAEC JOULIN depuis
  ekylibre/demo-data (`app/services/demo_load.py`, `doc/site.md` « Démo en ligne ») ; lancée au démarrage de la
  démo et par `POST /api/v1/demo/reload`.
"""
from datetime import date

import click
from flask.cli import AppGroup

agenda_cli = AppGroup("agenda", help="Échéancier des exploitations.")


@agenda_cli.command("send-weekly")
@click.option("--date", "day", default=None, help="Jour de référence (AAAA-MM-JJ), aujourd'hui par défaut.")
@click.option("--dry-run", is_flag=True, help="Calcule et liste les envois sans rien envoyer ni enregistrer.")
def send_weekly_command(day, dry_run):
    """Envoie le résumé de la semaine (un envoi au plus par utilisateur et par semaine)."""
    from app.services import agenda_summary

    try:
        on = date.fromisoformat(day) if day else date.today()
    except ValueError:
        raise click.BadParameter("date attendue au format AAAA-MM-JJ", param_hint="--date") from None
    stats = agenda_summary.send_weekly(on, dry_run=dry_run, log=click.echo)
    click.echo(f"{stats['instances']} exploitation(s), {stats['sent']} envoi(s), {stats['skipped']} ignoré(s), "
               f"{stats['failed']} échec(s), {stats['notifications']} notification(s).")
    if stats["failed"]:
        raise SystemExit(1)


demo_cli = AppGroup("demo", help="Démo unifiée GAEC JOULIN (ekylibre/demo-data).")


@demo_cli.command("load")
@click.option("--ref", default=None, help="Étiquette de ekylibre/demo-data (défaut : dernière version publiée).")
@click.option("--path", default=None, help="Clone local de demo-data (au lieu de GitHub).")
@click.option("--today", default=None, help="Jour du chargement (AAAA-MM-JJ, tests du décalage des dates).")
def demo_load_command(ref, path, today):
    """Charge le GAEC JOULIN ; l'ancienne base reste en place en cas d'échec."""
    from app.services import demo_load

    _drop_root_privileges()

    try:
        day = date.fromisoformat(today) if today else None
    except ValueError:
        raise click.BadParameter("date attendue au format AAAA-MM-JJ", param_hint="--today") from None
    wanted = path or ref or "latest"
    demo_load.write_state(state="running", ref=wanted, started_at=demo_load.now_iso(), finished_at=None, error=None)
    try:
        summary = demo_load.load(ref=ref, path=path, today=day)
    except Exception as exc:  # noqa: BLE001 — état écrit pour la route de suivi, code de sortie non nul
        demo_load.write_state(state="failed", finished_at=demo_load.now_iso(), error=str(exc)[:1000])
        click.echo(f"Échec du chargement de la démo ({wanted}) : {exc}", err=True)
        raise SystemExit(1) from None
    demo_load.write_state(state="done", ref=summary["ref"], version=summary["version"],
                          finished_at=demo_load.now_iso(), error=None)
    loaded = ", ".join(f"{k} {v}" for k, v in summary["counts"].items())
    click.echo(f"Démo {summary['version']} chargée (jour {summary['today']}, décalage {summary['delta']} an(s)) : "
               f"{loaded} ; clé de Duke {'posée' if summary['service_key'] else 'absente (LYVRE_DEMO_SERVICE_KEY)'}.")


def _drop_root_privileges() -> None:
    """Lancée en root (`docker exec … flask demo load`), la commande prend l'identité du propriétaire du
    dossier d'instance (appuser dans l'image) : sinon la base et les fichiers d'état seraient à root, et le
    serveur ne pourrait plus y écrire (« attempt to write a readonly database »)."""
    import os

    from flask import current_app

    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return
    st = os.stat(current_app.instance_path)
    if st.st_uid == 0:
        return
    os.setgroups([])
    os.setgid(st.st_gid)
    os.setuid(st.st_uid)


def register_commands(app):
    app.cli.add_command(agenda_cli)
    app.cli.add_command(demo_cli)
