import pytest

pytest.importorskip("flask", reason="Flask optional for the domain-only spike")
from app import create_app


def test_public_health_only(monkeypatch):
    app = create_app({"TESTING": True})
    # Public liveness/login checks must never connect to a local external DB.
    from app.extensions import db

    def forbidden_connection(*args, **kwargs):
        pytest.fail("Public page attempted a database connection")

    with app.app_context():
        monkeypatch.setattr(db.engine, "connect", forbidden_connection)
    client = app.test_client()
    r = client.get("/health")
    assert r.status_code == 200 and r.json == {"status": "ok"}
    assert r.headers["Cache-Control"] == "no-store"
    assert client.post("/health").status_code == 405
    assert client.get("/login").status_code == 200


def test_undeclared_route_denied():
    app = create_app({"TESTING": True})

    @app.get("/unreviewed")
    def unreviewed():
        return "must not be visible"

    response = app.test_client().get("/unreviewed")
    assert response.status_code == 403
    assert b"must not be visible" not in response.data
