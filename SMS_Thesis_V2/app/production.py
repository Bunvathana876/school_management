"""Production entry-point plumbing; HTTP proxy trust is opt-in and peer-bound."""

import os
import stat
from ipaddress import IPv4Address, ip_address

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from werkzeug.middleware.proxy_fix import ProxyFix


def load_signing_key(path):
    """Load one small owner-only regular file; never expose it in errors."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, encoding="ascii") as secret:
            mode = os.fstat(secret.fileno())
            if (
                not stat.S_ISREG(mode.st_mode)
                or mode.st_size > 257
                or mode.st_uid != os.geteuid()
                or mode.st_mode & 0o077
            ):
                raise ValueError
            value = secret.read(257).strip()
            if not 32 <= len(value) <= 256 or any(
                not 33 <= ord(c) <= 126 for c in value
            ):
                raise ValueError
            return value
    except (OSError, ValueError, TypeError):
        raise ValueError(
            "SMS_SECRET_KEY_FILE must be a private runtime signing key"
        ) from None


def trust_single_edge(application, proxy_ip):
    """Accept exactly one valid, edge-overwritten address and HTTPS scheme."""
    trusted = str(IPv4Address(proxy_ip))
    forwarded = ProxyFix(
        application, x_for=1, x_proto=1, x_host=0, x_port=0, x_prefix=0
    )

    def wsgi(environ, start_response):
        if (
            environ.get("REMOTE_ADDR") == trusted
            and environ.get("HTTP_X_FORWARDED_PROTO") == "https"
        ):
            try:
                ip_address(environ.get("HTTP_X_FORWARDED_FOR", ""))
            except ValueError:
                pass
            else:
                return forwarded(environ, start_response)
        return application(environ, start_response)

    return wsgi


def create_production_app():
    from app import create_app

    if os.environ.get("SMS_ENV") != "production":
        raise ValueError("Gunicorn entry point requires SMS_ENV=production")
    try:
        runtime = make_url(os.environ.get("DATABASE_URL", ""))
    except (ArgumentError, TypeError, ValueError):
        raise ValueError("Supply a PostgreSQL runtime DATABASE_URL") from None
    if runtime.password is not None:
        raise ValueError("Use a mounted PGPASSFILE rather than an inline password")
    signing_key = load_signing_key(os.environ.get("SMS_SECRET_KEY_FILE"))
    app = create_app({"SECRET_KEY": signing_key})
    app.wsgi_app = trust_single_edge(app.wsgi_app, os.environ.get("SMS_PROXY_IP"))
    return app
