import os

from flask import Flask


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=os.path.join(app.instance_path, "quantlab.db"),
        SESSION_COOKIE_SAMESITE="Lax",
    )
    # QUANTLAB_SECRET_KEY (required for sessions), QUANTLAB_DATABASE, QUANTLAB_SESSION_COOKIE_SECURE, ...
    app.config.from_prefixed_env("QUANTLAB")
    if test_config:
        app.config.update(test_config)
    os.makedirs(os.path.dirname(app.config["DATABASE"]) or ".", exist_ok=True)

    from . import auth, catalog, db

    db.init_app(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(catalog.bp)
    app.cli.add_command(auth.create_admin)
    return app
