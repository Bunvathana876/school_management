"""Local development entry point; production uses the factory through Gunicorn."""

from pathlib import Path

from dotenv import load_dotenv

from app import create_app


def __getattr__(name):
    if name != "app":
        raise AttributeError(name)
    # Gunicorn explicitly resolves run:app. Ordinary imports and the local
    # launcher keep their existing behavior and never load the production app.
    from app.production import create_production_app

    return create_production_app()


if __name__ == "__main__":
    # Explicit project-local file; injected environment wins. Importing this
    # module does not load secrets or start a server.
    load_dotenv(Path(__file__).with_name(".env"), override=False)
    application = create_app()
    if application.config["SMS_ENV"] != "development":
        raise SystemExit(
            "run.py is development-only; use the production WSGI entry point"
        )
    application.run(host="127.0.0.1", port=5000, debug=False)
