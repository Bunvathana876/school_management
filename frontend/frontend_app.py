"""Flask/Jinja frontend overlay wrapping SMS_Thesis_V2 without modifying original files."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Prevent Python from writing __pycache__ / .pyc files into the read-only SMS_Thesis_V2 tree.
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True

FRONTEND_DIR = Path(__file__).resolve().parent
SMS_ROOT = FRONTEND_DIR.parent / "SMS_Thesis_V2"

for entry in (str(FRONTEND_DIR), str(SMS_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from flask import Flask, redirect, send_from_directory, url_for  # noqa: E402
from jinja2 import ChoiceLoader, FileSystemLoader  # noqa: E402
from werkzeug.security import safe_join  # noqa: E402

from app import create_app as create_backend_app  # noqa: E402
from app.security.decorators import ROLES, role_required  # noqa: E402
from ui_context import register_ui_context  # noqa: E402

FRONTEND_TEMPLATES = FRONTEND_DIR / "templates"
FRONTEND_STATIC = FRONTEND_DIR / "static"


def create_frontend_app(config=None) -> Flask:
    """Create the SMS application with the frontend Jinja template and static asset overlay."""
    app = create_backend_app(config)

    # Overlay frontend templates ahead of SMS_Thesis_V2 templates (preserving pdf/* untouched).
    app.jinja_loader = ChoiceLoader(
        [
            FileSystemLoader(str(FRONTEND_TEMPLATES)),
            app.jinja_loader,
        ]
    )

    # Overlay frontend static files (css/, js/, fonts/) ahead of SMS_Thesis_V2 static assets.
    backend_static = app.view_functions["static"]

    def overlaid_static(filename: str):
        candidate = safe_join(str(FRONTEND_STATIC), filename)
        if candidate is not None and Path(candidate).is_file():
            return send_from_directory(str(FRONTEND_STATIC), filename)
        # Flask's own static view is a keyword-only lambda, so pass by name.
        return backend_static(filename=filename)

    app.view_functions["static"] = overlaid_static

    # Root convenience redirect protected by the existing session guard:
    # unauthenticated browsers redirect to /login; authenticated users redirect to their workspace.
    @app.get("/")
    @role_required(*ROLES)
    def root_entry():
        return redirect(url_for("auth.dashboard"), code=303)

    register_ui_context(app)
    # Read-only JSON for the Next.js frontend; reuses the original guards.
    from integration.api import register_api

    register_api(app)
    return app
