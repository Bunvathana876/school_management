"""Local development server launcher for the SMS frontend overlay."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True

FRONTEND_DIR = Path(__file__).resolve().parent
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from dotenv import load_dotenv  # noqa: E402

from frontend_app import create_frontend_app  # noqa: E402


def __getattr__(name: str):
    if name != "app":
        raise AttributeError(name)
    load_dotenv(FRONTEND_DIR / ".env", override=False)
    return create_frontend_app()


if __name__ == "__main__":
    load_dotenv(FRONTEND_DIR / ".env", override=False)
    application = create_frontend_app()
    if application.config["SMS_ENV"] != "development":
        raise SystemExit("frontend/run.py is development-only; use Gunicorn in production.")
    host = os.environ.get("FRONTEND_HOST", "127.0.0.1")
    port = int(os.environ.get("FRONTEND_PORT", "5001"))
    application.run(host=host, port=port, debug=False)
