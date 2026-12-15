"""Production WSGI entry point for the Flask + integration overlay."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

FRONTEND_DIR = Path(__file__).resolve().parent
SMS_ROOT = FRONTEND_DIR.parent / "SMS_Thesis_V2"

for entry in (str(FRONTEND_DIR), str(SMS_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from app.production import load_signing_key, trust_single_edge  # noqa: E402
from frontend_app import create_frontend_app  # noqa: E402


def create_production_frontend_app():
    if os.environ.get("SMS_ENV") != "production":
        raise ValueError("Gunicorn entry point requires SMS_ENV=production")
    try:
        runtime = make_url(os.environ.get("DATABASE_URL", ""))
    except (ArgumentError, TypeError, ValueError):
        raise ValueError("Supply a PostgreSQL runtime DATABASE_URL") from None
    if runtime.password is not None:
        raise ValueError("Use a mounted PGPASSFILE rather than an inline password")
    signing_key = load_signing_key(os.environ.get("SMS_SECRET_KEY_FILE"))
    app = create_frontend_app({"SECRET_KEY": signing_key})
    app.wsgi_app = trust_single_edge(app.wsgi_app, os.environ.get("SMS_PROXY_IP"))
    return app


def __getattr__(name):
    if name == "app":
        return create_production_frontend_app()
    raise AttributeError(name)
