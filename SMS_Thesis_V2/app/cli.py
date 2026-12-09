"""Explicit local bootstrap; importing this module never seeds anything."""

import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.extensions import db
from app.services.seed_service import seed_initial


@click.command("seed-initial")
@click.option("--admin-code", default="ADM-001", show_default=True)
@with_appcontext
def seed_initial_command(admin_code):
    """Create the initial admin and unapproved demo catalogs/policy atomically."""
    if current_app.config["SMS_ENV"] not in {"development", "testing"}:
        raise click.ClickException("Demo bootstrap is disabled in production")

    def password_provider():
        return click.prompt(
            "Initial admin password (15–256 characters)",
            hide_input=True,
            confirmation_prompt=True,
        )

    try:
        with Session(db.engine) as session:
            count = seed_initial(session, password_provider, admin_code=admin_code)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from None
    except SQLAlchemyError:
        # Database exception strings can contain bound credential parameters.
        raise click.ClickException(
            "Bootstrap failed; transaction rolled back. Check migrations, privileges and reference conflicts."
        ) from None
    click.echo(
        f"Created {count} records; existing records preserved. Academic values are unapproved DEMO data."
    )


def register_cli(app):
    app.cli.add_command(seed_initial_command)
    app.cli.add_command(purge_import_previews_command)


@click.command("purge-import-previews")
@with_appcontext
def purge_import_previews_command():
    """Erase expired CSV preview payloads; preserve non-personal job history."""
    from app.services.import_service import purge_expired_previews

    try:
        count = purge_expired_previews()
    except SQLAlchemyError:
        raise click.ClickException(
            "Preview cleanup failed; no changes committed."
        ) from None
    click.echo(f"Expired {count} CSV previews; personal payloads erased.")
