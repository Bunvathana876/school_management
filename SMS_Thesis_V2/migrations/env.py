"""Migrations use a separately supplied owner URL, never the web worker engine."""

import os
from logging.config import fileConfig

from alembic import context
from flask import current_app
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from app.models.base import ExactNumeric, UTCDateTime

config = context.config
fileConfig(config.config_file_name)
target_metadata = current_app.extensions["migrate"].db.metadata


def render_type(kind, value, _context):
    """Keep future generated revisions independent of live application types."""
    if kind == "type" and isinstance(value, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    if kind == "type" and isinstance(value, ExactNumeric):
        return f"sa.Numeric(precision={value.impl.precision}, scale={value.impl.scale})"
    return False


def owner_url():
    try:
        url = make_url(os.environ.get("SMS_MIGRATION_DATABASE_URL", ""))
    except (ArgumentError, TypeError):
        raise ValueError(
            "Supply SMS_MIGRATION_DATABASE_URL for the migration process only"
        ) from None
    runtime = make_url(current_app.config["SQLALCHEMY_DATABASE_URI"])
    if (
        url.drivername not in {"postgresql", "postgresql+psycopg2"}
        or url.username != "sms_owner"
    ):
        raise ValueError("Migrations require PostgreSQL sms_owner")
    url = url.set(drivername="postgresql+psycopg2")
    if url.set(username="same", password=None) != runtime.set(
        username="same", password=None
    ):
        raise ValueError(
            "Migration and runtime URLs must identify the same PostgreSQL endpoint/database"
        )
    return url


url = owner_url()
if context.is_offline_mode():
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool, hide_parameters=True)
    try:
        with engine.connect() as connection:
            # A URL username alone is not proof of the connected DB identity.
            if (
                connection.exec_driver_sql("SELECT current_user").scalar_one()
                != "sms_owner"
            ):
                raise ValueError("Migration connection must run as sms_owner")
            connection.commit()
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                compare_server_default=True,
                render_item=render_type,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
