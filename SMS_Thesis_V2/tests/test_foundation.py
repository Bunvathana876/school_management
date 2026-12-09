"""Stage 1 request/config boundaries, independent of any identity implementation."""

import secrets

import pytest
from flask import request, session
from flask_login import current_user
from flask_wtf.csrf import generate_csrf

from app import create_app
from app.config import DevelopmentConfig, ProductionConfig
from app.config import TestingConfig as TestConfig
from app.extensions import db
from app.security.decorators import public


def configured(environment="development", **overrides):
    return {
        "SMS_ENV": environment,
        "SECRET_KEY": secrets.token_hex(32),
        "SQLALCHEMY_DATABASE_URI": "postgresql+psycopg2://sms_app_user@localhost/sms_test",
        "TRUSTED_HOSTS": ["localhost", "sms.example"],
        **overrides,
    }


@pytest.mark.parametrize("name", ["development", "testing", "production"])
def test_extensions_initialize_without_database_connection(name, mfa_key_file):
    app = create_app(configured(name, MFA_KEY_FILE=str(mfa_key_file)))
    assert {"sqlalchemy", "migrate", "csrf"}.issubset(app.extensions)
    assert app.login_manager is not None
    with app.app_context():
        assert db.engine.url.drivername == "postgresql+psycopg2"
        assert (
            "users" in db.metadata.tables
        )  # Registration must not connect or migrate.
    assert "db" in app.cli.commands


def test_separate_factory_instances_do_not_share_secrets_or_engines():
    first, second = create_app("testing"), create_app("testing")
    assert first.secret_key != second.secret_key
    with first.app_context():
        engine = db.engine
    with second.app_context():
        assert db.engine is not engine


@pytest.mark.parametrize("cls", [DevelopmentConfig, TestConfig, ProductionConfig])
def test_configuration_classes(cls, monkeypatch, mfa_key_file):
    monkeypatch.setenv("SECRET_KEY", secrets.token_hex(32))
    monkeypatch.setenv("DATABASE_URL", "postgresql://sms_app_user@localhost/sms_test")
    monkeypatch.setenv("TRUSTED_HOSTS", "sms.example")
    monkeypatch.setenv("SMS_MFA_KEY_FILE", str(mfa_key_file))
    app = create_app(cls)
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Strict"
    assert app.config["SESSION_COOKIE_SECURE"] is (cls is ProductionConfig)


@pytest.mark.parametrize(
    "overrides",
    [
        {"SECRET_KEY": None},
        {"SECRET_KEY": ""},
        {"SECRET_KEY": secrets.token_hex(15)},
        {"SQLALCHEMY_DATABASE_URI": None},
        {"SQLALCHEMY_DATABASE_URI": "invalid"},
        {"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"},
        {"SQLALCHEMY_DATABASE_URI": "postgresql://sms_owner@localhost/sms"},
        {"SQLALCHEMY_DATABASE_URI": "postgresql://sms_app_user@localhost"},
        {"SQLALCHEMY_DATABASE_URI": "postgresql+psycopg://sms_app_user@localhost/sms"},
        {"SESSION_COOKIE_HTTPONLY": False},
        {"SESSION_COOKIE_SAMESITE": "Lax"},
        {"WTF_CSRF_ENABLED": False},
        {"WTF_CSRF_CHECK_DEFAULT": False},
        {"WTF_CSRF_METHODS": {"POST"}},
        {"SQLALCHEMY_BINDS": {"unsafe": "sqlite://"}},
    ],
)
def test_invalid_configuration_fails_closed(overrides):
    with pytest.raises(ValueError):
        create_app(configured(**overrides))


def test_minimum_secret_boundary():
    create_app(configured(SECRET_KEY=secrets.token_hex(16)))


def test_missing_environment_and_unknown_environment():
    with pytest.raises(ValueError, match="SECRET_KEY"):
        create_app()
    with pytest.raises(ValueError, match="SMS_ENV"):
        create_app("prodution")


@pytest.mark.parametrize(
    "override",
    [
        {"DEBUG": True},
        {"TESTING": True},
        {"SESSION_COOKIE_SECURE": False},
        {"REQUIRE_HTTPS": False},
        {"TRUSTED_HOSTS": None},
    ],
)
def test_production_rejects_unsafe_settings(override):
    with pytest.raises(ValueError):
        create_app(configured("production", **override))


def test_testing_flag_does_not_silently_override_production_environment(monkeypatch):
    monkeypatch.setenv("SMS_ENV", "production")
    overrides = configured(TESTING=True)
    del overrides["SMS_ENV"]
    with pytest.raises(ValueError, match="Production"):
        create_app(overrides)


def test_production_rejects_flask_cli_debug_flag(monkeypatch):
    monkeypatch.setenv("FLASK_DEBUG", "1")
    with pytest.raises(ValueError, match="Production"):
        create_app(configured("production"))


@pytest.mark.parametrize(
    "role", ["super_admin", "academic_admin", "teacher", "student", "parent"]
)
def test_client_session_claims_never_enable_protected_routes(role):
    app = create_app("testing")

    @app.get("/unreviewed")
    def unreviewed():
        pytest.fail("Protected endpoint executed before identity/policy layer exists")

    client = app.test_client()
    with client.session_transaction() as stored:
        stored.update(_user_id="1", role=role, mfa_verified=True, phase="full")
    assert client.get("/unreviewed").status_code == 403


def test_health_endpoint_name_does_not_grant_access():
    app = create_app("testing")
    app.view_functions["health"] = lambda: "undeclared replacement"
    assert app.test_client().get("/health").status_code == 403


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_public_metadata_never_bypasses_csrf(method):
    app = create_app("testing")
    writes = []

    app.view_functions.pop("auth.login")

    @app.get("/test-token", endpoint="auth.login")
    @public
    def token():
        return generate_csrf()

    @app.route("/test-write", endpoint="auth.reset_password", methods=[method])
    @public
    def write():
        writes.append(request.method)
        return "ok"

    client = app.test_client()
    valid = client.get("/test-token").text
    assert client.open("/test-write", method=method).status_code == 400
    assert (
        client.open(
            "/test-write", method=method, headers={"X-CSRFToken": "invalid"}
        ).status_code
        == 400
    )
    assert writes == []
    assert (
        client.open(
            "/test-write", method=method, headers={"X-CSRFToken": valid}
        ).status_code
        == 200
    )
    assert writes == [method]


def test_safe_error_pages_and_headers():
    app = create_app({"TESTING": True, "PROPAGATE_EXCEPTIONS": False})

    app.view_functions.pop("auth.login")

    @app.get("/failure", endpoint="auth.login")
    @public
    def failure():
        raise RuntimeError("internal diagnostic must not reach the browser")

    @app.get("/denied")
    def denied():
        return "protected"

    client = app.test_client()
    for path, status in [("/missing", 404), ("/denied", 403), ("/failure", 500)]:
        response = client.get(path)
        assert response.status_code == status
        assert f"<h1>{status}" in response.text
        assert "internal diagnostic" not in response.text
        assert "Traceback" not in response.text
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Cache-Control"] == "no-store"
        assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]


def test_static_scope_and_traversal():
    client = create_app("testing").test_client()
    assert client.get("/static/css/base.css").status_code == 200
    for path in [
        "/static/private/report.pdf",
        "/static/../config.py",
        "/static/css/../../config.py",
    ]:
        assert client.get(path).status_code == 404


def test_production_transport_host_and_cookie_boundaries(mfa_key_file):
    app = create_app(configured("production", MFA_KEY_FILE=str(mfa_key_file)))

    app.view_functions.pop("auth.login")

    @app.get("/test-cookie", endpoint="auth.login")
    @public
    def cookie():
        session["synthetic_probe"] = True
        return generate_csrf()

    client = app.test_client()
    assert client.get("/health", base_url="http://sms.example").status_code == 400
    assert (
        client.get(
            "/health",
            base_url="http://sms.example",
            headers={"X-Forwarded-Proto": "https"},
        ).status_code
        == 400
    )
    assert client.get("/health", base_url="https://attacker.example").status_code == 400
    assert client.get("/health", base_url="https://sms.example").status_code == 200
    cookie_header = client.get("/test-cookie", base_url="https://sms.example").headers[
        "Set-Cookie"
    ]
    assert all(
        flag in cookie_header for flag in ("Secure", "HttpOnly", "SameSite=Strict")
    )


def test_login_helper_never_trusts_cookie_identity():
    app = create_app("testing")

    app.view_functions.pop("auth.login")

    @app.get("/identity-probe", endpoint="auth.login")
    @public
    def identity():
        return {"authenticated": current_user.is_authenticated}

    client = app.test_client()
    with client.session_transaction() as stored:
        stored["_user_id"] = "synthetic-user"
    assert client.get("/identity-probe").json == {"authenticated": False}
