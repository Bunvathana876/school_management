"""Flask factory with explicit public endpoints and server-authorized workspaces."""

from flask import Flask, jsonify, render_template, request

from app.config import configure_app
from app.extensions import csrf, db, login_manager, migrate
from app.security.decorators import public
from app.security.session_guard import register_session_guard, register_transport_guard


def create_app(config=None) -> Flask:
    app = Flask(__name__)
    configure_app(app, config)

    db.init_app(app)
    from app import models  # noqa: F401 — register complete metadata, no connection
    from app.cli import register_cli

    register_cli(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    register_transport_guard(app)
    csrf.init_app(app)
    register_session_guard(app)
    from app.blueprints import admin_academic, admin_super, auth, portal, teacher

    for module in (auth, admin_super, admin_academic, teacher, portal):
        app.register_blueprint(module.bp)

    @app.get("/health")
    @public
    def health():
        # Liveness only: no database probe, version, config or credentials.
        return jsonify(status="ok")

    for status in (400, 403, 404, 409, 413, 500, 503):

        def error_page(_error, code=status):
            return render_template(f"errors/{code}.html"), code

        app.register_error_handler(status, error_page)

    from sqlalchemy.exc import SQLAlchemyError

    @app.errorhandler(SQLAlchemyError)
    def database_unavailable(_error):
        db.session.rollback()
        return render_template("errors/503.html"), 503

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = (
            "private, no-store"
            if response.mimetype in {"application/pdf", "application/zip"}
            else "no-store"
        )
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; font-src 'self'; "
            + (
                "img-src 'self' data:; "
                if request.endpoint == "auth.mfa_setup"
                else "img-src 'self'; "
            )
            + "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
            + (
                "; script-src 'self'; connect-src 'self'"
                if request.endpoint
                in {
                    "admin_academic.timetable_editor",
                    "admin_academic.timetable_print",
                    "teacher.attendance_sheet",
                }
                else ""
            )
        )
        return response

    return app
