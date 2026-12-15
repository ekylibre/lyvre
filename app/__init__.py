import os
from flask import Flask
from .config import config
from .extensions import db, migrate, login_manager, csrf


def create_app(config_name=None):
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "development")

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config.get(config_name, config["default"]))
    app.config.setdefault("MAX_CONTENT_LENGTH", 500 * 1024 * 1024)

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    # Environnement de la plateforme (APP_ENVIRONMENT : recette ou production) : vérifié avant tout.
    from .environment import register as register_environment
    register_environment(app)

    # Mode démonstration (LYVRE_DEMO) : premier hook, avant l'authentification et le CSRF.
    from .demo import register as register_demo
    register_demo(app)

    @app.before_request
    def _large_uploads():
        """Sauvegardes Ekylibre avec pièces (lot RE6) : limite relevée avant la lecture du formulaire (CSRF)."""
        from flask import request
        if request.path in ("/api/v1/imports/ekylibre/upload", "/api/v1/provisioning/uploads"):
            from .services.ekylibre.restore import MAX_UPLOAD
            request.max_content_length = MAX_UPLOAD + 1024 * 1024
        elif request.path == "/mcp" or request.path.startswith("/api/v1/agent/"):
            # Clés d'API (lot AK4) : une pièce de 10 Mo en base64 tient en 15 Mo ; rien au-delà.
            request.max_content_length = 15 * 1024 * 1024

    # Clés d'API (lot AK1) : authentification avant le CSRF, qui ne s'applique pas à une requête par clé.
    from .api_auth import register as register_api_auth
    register_api_auth(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Veuillez vous connecter."
    # API JSON : pas de redirection vers la page de connexion, mais une 401
    # (convertie en JSON par app.api.register_api).
    login_manager.blueprint_login_views["api"] = None

    # Import models so Alembic can detect them
    from . import models  # noqa: F401
    from .services import ledger_guard  # noqa: F401  (garde et historique des écritures, lot F1)

    from .tenant import register_tenant_hooks
    register_tenant_hooks(app)
    from .api_auth import register_limits
    register_limits(app)
    from .association_only import register_association_guard
    register_association_guard(app)

    from .views.reports import bp as reports_bp
    from .views.auth import bp as auth_bp
    from .views.entities import bp as entities_bp
    from .views.impact import bp as impact_bp
    from .views.activity_report import bp as activity_report_bp
    from .views.instances import bp as instances_bp
    from .views.fec import bp as fec_bp
    from .views.purchases import bp as purchases_bp
    from .views.exports import bp as exports_bp
    from .views.integrations import legacy_bp as external_connections_bp
    from .views.agenda_mail import bp as agenda_mail_bp

    # Pages migrées vers la SPA : avant les blueprints (un doublon d'endpoint échoue).
    from .spa import register_spa
    register_spa(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(entities_bp)
    app.register_blueprint(impact_bp)
    app.register_blueprint(activity_report_bp)
    app.register_blueprint(instances_bp)
    app.register_blueprint(fec_bp)
    app.register_blueprint(purchases_bp)
    app.register_blueprint(exports_bp)
    app.register_blueprint(external_connections_bp)
    app.register_blueprint(agenda_mail_bp)

    _register_template_filters(app)

    from .frontend import register_frontend
    register_frontend(app)

    from .api import register_api
    register_api(app)

    # Provisioning par billing (lot L4) : jeton Keycloak de billing, hors session.
    from .provisioning.routes import register as register_provisioning
    register_provisioning(app)
    # Connexion par le compte Ekylibre (lot L4.1).
    from .oidc import register as register_oidc
    register_oidc(app)

    # Serveur MCP (lot AK2) : POST /mcp, par clé d'API.
    from .mcp_server import register as register_mcp
    register_mcp(app)

    from .commands import register_commands
    register_commands(app)

    return app


def _register_template_filters(app):
    # Gabarits du rapport d'activité (PDF, exports).
    @app.template_filter("euros")
    def euros_filter(cents):
        if cents is None:
            return "0,00 €"
        return f"{cents / 100:,.2f} €".replace(",", " ").replace(".", ",")
