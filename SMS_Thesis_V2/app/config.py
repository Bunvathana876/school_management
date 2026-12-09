"""Environment-specific settings with startup validation and no secret defaults."""

import os
import secrets
from collections.abc import Mapping
from typing import ClassVar

from flask import Flask
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class BaseConfig:
    DEBUG = False
    TESTING = False
    SECRET_KEY = None
    SQLALCHEMY_DATABASE_URI = None
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS: ClassVar[dict] = {
        "pool_pre_ping": True,
        "hide_parameters": True,
    }
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Strict"
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Strict"
    REMEMBER_COOKIE_SECURE = False
    WTF_CSRF_ENABLED = True
    WTF_CSRF_CHECK_DEFAULT = True
    WTF_CSRF_METHODS: ClassVar[set] = {"POST", "PUT", "PATCH", "DELETE"}
    MAX_CONTENT_LENGTH = 1024 * 1024
    MAX_FORM_MEMORY_SIZE = 64 * 1024
    MAX_FORM_PARTS = 100
    REQUIRE_HTTPS = False
    SCHOOL_TIMEZONE = "Asia/Phnom_Penh"
    # The architecture's server-side token/UA policy replaces Flask-Login's
    # independent signed-cookie/IP heuristic. Remember-cookie IDs are ignored.
    SESSION_PROTECTION = None
    MFA_KEY_FILE = None


class DevelopmentConfig(BaseConfig):
    """Local-only server. Debug is opt-in through the Flask CLI."""


class TestingConfig(BaseConfig):
    """CSRF remains enabled; tests create ephemeral keys and isolated DBs."""

    TESTING = True


class ProductionConfig(BaseConfig):
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True
    REQUIRE_HTTPS = True


CONFIGS = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def configure_app(app: Flask, config=None) -> None:
    """Read the environment at factory time, so apps never share stale settings."""
    overrides = dict(config) if isinstance(config, Mapping) else {}
    if (
        overrides.get("TESTING") is True
        and "SMS_ENV" not in overrides
        and os.environ.get("SMS_ENV") != "production"
    ):
        name = "testing"
    else:
        name = overrides.get("SMS_ENV", os.environ.get("SMS_ENV", "development"))
    if isinstance(config, str):
        name = config
    if isinstance(config, type) and issubclass(config, BaseConfig):
        config_class = config
        name = next(
            (key for key, cls in CONFIGS.items() if issubclass(config, cls)), None
        )
        if name is None:
            raise ValueError(
                "Use a DevelopmentConfig, TestingConfig or ProductionConfig subclass."
            )
    else:
        if config is not None and not isinstance(config, (str, Mapping)):
            raise TypeError("config must be a name, configuration class or mapping")
        if name not in CONFIGS:
            raise ValueError("SMS_ENV must be development, testing or production")
        config_class = CONFIGS[name]

    app.config.from_object(config_class)
    app.config["SMS_ENV"] = name
    if "SECRET_KEY" in os.environ:
        app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
    if "DATABASE_URL" in os.environ:
        app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
    if "SMS_MFA_KEY_FILE" in os.environ:
        app.config["MFA_KEY_FILE"] = os.environ["SMS_MFA_KEY_FILE"]
    hosts = os.environ.get("TRUSTED_HOSTS", "")
    app.config["TRUSTED_HOSTS"] = [
        host.strip() for host in hosts.split(",") if host.strip()
    ] or None
    app.config.update(overrides)

    if name == "testing":
        # HTTP tests need no connection. DB tests use their private PostgreSQL
        # socket. Never silently replace PostgreSQL with SQLite.
        if not app.config["SECRET_KEY"]:
            app.config["SECRET_KEY"] = secrets.token_hex(32)
        if not app.config["SQLALCHEMY_DATABASE_URI"]:
            app.config["SQLALCHEMY_DATABASE_URI"] = (
                "postgresql+psycopg2://sms_app_user@127.0.0.1/sms_test"
            )

    secret = app.config["SECRET_KEY"]
    if not isinstance(secret, str) or len(secret) < 32:
        raise ValueError(
            "SECRET_KEY must be supplied and contain at least 32 characters"
        )
    try:
        url = make_url(app.config["SQLALCHEMY_DATABASE_URI"])
    except (ArgumentError, TypeError):
        raise ValueError(
            "DATABASE_URL must be a PostgreSQL runtime connection URL"
        ) from None
    if url.drivername not in {"postgresql", "postgresql+psycopg2"}:
        raise ValueError("DATABASE_URL must use PostgreSQL with psycopg2")
    if url.username != "sms_app_user" or not url.database:
        raise ValueError(
            "DATABASE_URL must name sms_app_user and a database; owner access is forbidden"
        )
    app.config["SQLALCHEMY_DATABASE_URI"] = url.set(drivername="postgresql+psycopg2")
    if app.config.get("SQLALCHEMY_BINDS"):
        raise ValueError(
            "Additional database binds require a separate architecture review"
        )

    if (
        not app.config["SESSION_COOKIE_HTTPONLY"]
        or app.config["SESSION_COOKIE_SAMESITE"] != "Strict"
    ):
        raise ValueError("Session cookies require HttpOnly and SameSite=Strict")
    if not app.config["WTF_CSRF_ENABLED"] or not app.config["WTF_CSRF_CHECK_DEFAULT"]:
        raise ValueError("Global CSRF protection cannot be disabled")
    if not {"POST", "PUT", "PATCH", "DELETE"}.issubset(app.config["WTF_CSRF_METHODS"]):
        raise ValueError("CSRF must cover all unsafe methods")
    if name == "production":
        cli_debug = os.environ.get("FLASK_DEBUG", "").lower() not in {
            "",
            "0",
            "false",
            "no",
        }
        if app.config["DEBUG"] or app.config["TESTING"] or cli_debug:
            raise ValueError("Production must not enable DEBUG or TESTING")
        if not app.config["SESSION_COOKIE_SECURE"] or not app.config["REQUIRE_HTTPS"]:
            raise ValueError("Production requires Secure cookies and HTTPS")
        if not app.config["TRUSTED_HOSTS"]:
            raise ValueError("Production requires explicit TRUSTED_HOSTS")
        if not app.config.get("MFA_KEY_FILE"):
            raise ValueError("Production requires an external MFA_KEY_FILE")

    load_mfa_keys(app)


def load_mfa_keys(app):
    """External, owner-only JSON key ring; never expose keys through app.config."""
    import json
    import re
    import stat

    from cryptography.fernet import Fernet

    path = app.config.get("MFA_KEY_FILE")
    app.extensions["sms_mfa_keys"] = None
    if not path:
        return  # MFA operations fail closed with 503; health/migrations still work.
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "r", encoding="utf-8") as handle:
            info = os.fstat(handle.fileno())
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_mode & 0o077
                or info.st_uid != os.geteuid()
            ):
                raise ValueError
            data = json.loads(handle.read(16385))
        active, keys = data["active"], data["keys"]
        if not isinstance(keys, dict) or not 1 <= len(keys) <= 5 or active not in keys:
            raise ValueError
        if any(not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key) for key in keys):
            raise ValueError
        app.extensions["sms_mfa_keys"] = (
            active,
            {version: Fernet(key) for version, key in keys.items()},
        )
    except (OSError, ValueError, TypeError, KeyError):
        raise ValueError(
            "MFA key file must be a private, valid, versioned Fernet key ring"
        ) from None
