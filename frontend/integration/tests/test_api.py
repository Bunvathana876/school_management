"""Security and behavior tests for the read-only JSON integration layer.

These run against the live local development database (seeded by
`scripts/local_db.py seed-demo`) because the guarantees under test — server
session validation, role and object policies, audit logging — only exist with
real PostgreSQL. Each test signs in through the original login and MFA forms.

Run:  cd frontend && .venv/bin/python -m pytest -q -p no:cacheprovider integration/tests
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[2]
SMS_ROOT = FRONTEND.parent / "SMS_Thesis_V2"
for entry in (str(FRONTEND), str(SMS_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

HTML = {"Accept": "text/html"}
CREDENTIALS = FRONTEND / ".runtime" / "credentials.json"
ROLE_ENDPOINTS = {
    "ADM-001": [
        "/api/admin/super/metrics",
        "/api/admin/super/users",
        "/api/admin/super/audit-logs",
    ],
    "ACA-001": [
        "/api/admin/academic/metrics",
        "/api/admin/academic/resources/classes",
        "/api/admin/academic/parent-links",
        "/api/admin/academic/attendance",
        "/api/admin/academic/gradebooks",
        "/api/admin/academic/publications",
        "/api/admin/academic/reports",
    ],
    "TCH-001": ["/api/teacher/metrics", "/api/teacher/week", "/api/teacher/gradebooks"],
    "STU-001": ["/api/portal/overview", "/api/portal/reports"],
    "PAR-001": ["/api/portal/overview", "/api/portal/reports"],
}
ALL_ENDPOINTS = sorted({path for paths in ROLE_ENDPOINTS.values() for path in paths})
SECRET_KEYS = re.compile(
    r'"(password|password_hash|totp|totp_secret|encrypted_mfa_secret|'
    r'token|token_digest|secret|sms_session_token)"',
    re.IGNORECASE,
)

if not CREDENTIALS.is_file():
    pytest.skip(
        "Seed the local database first: scripts/local_db.py seed-demo",
        allow_module_level=True,
    )


@pytest.fixture(scope="module")
def app():
    from dotenv import load_dotenv

    load_dotenv(FRONTEND / ".env", override=True)
    from frontend_app import create_frontend_app

    return create_frontend_app()


@pytest.fixture(scope="module")
def accounts(app):
    """Clear only the development throttle counters, never the limiter itself.

    The backend allows 30 sign-ins per source per 15 minutes. A full run signs
    in seven times, so consecutive runs would otherwise hit a genuine 401. The
    runtime role has no DELETE on auth_throttles (by design), so this uses the
    owner connection, the same privilege boundary a dev-box restart would. The
    limit stays fully enforced in application code.
    """
    from sqlalchemy import create_engine, make_url, text

    runtime = make_url(app.config["SQLALCHEMY_DATABASE_URI"])
    owner = runtime.set(username="sms_owner")
    engine = create_engine(owner)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM auth_throttles"))
    engine.dispose()
    return json.loads(CREDENTIALS.read_text())["accounts"]


def csrf(client, path):
    page = client.get(path, headers=HTML)
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.text)
    assert match, f"No CSRF token on {path} ({page.status_code})"
    return match.group(1)


def fresh_code(app, code: str, secret: str) -> str:
    """The backend stores the last accepted TOTP step and rejects replays.

    Wait until the current step is newer than the stored one, so repeated test
    runs never reuse a code (the replay protection itself stays untouched).
    """
    import time

    import pyotp
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.extensions import db
    from app.models import User

    with app.app_context(), Session(db.engine) as store:
        accepted = store.scalar(
            select(User.mfa_last_accepted_step).where(User.user_code == code)
        )
    while int(time.time()) // 30 <= (accepted or -1):
        time.sleep(1)
    return pyotp.TOTP(secret).now()


def sign_in(app, accounts, code):
    client = app.test_client()
    account = accounts[code]
    response = client.post(
        "/login",
        data={
            "identifier": code,
            "password": account["password"],
            "csrf_token": csrf(client, "/login"),
        },
        headers=HTML,
    )
    assert response.status_code == 303, response.status_code
    if account.get("totp_secret"):
        response = client.post(
            "/mfa/verify",
            data={
                "code": fresh_code(app, code, account["totp_secret"]),
                "csrf_token": csrf(client, "/mfa/verify"),
            },
            headers=HTML,
        )
        assert response.status_code == 303, response.status_code
    return client


@pytest.fixture(scope="module")
def clients(app, accounts):
    return {code: sign_in(app, accounts, code) for code in ROLE_ENDPOINTS}


@pytest.mark.parametrize("path", ALL_ENDPOINTS + ["/api/session"])
def test_anonymous_requests_are_denied(app, path):
    response = app.test_client().get(path)
    # JSON clients are never redirected to an HTML page; they get a plain denial.
    assert response.status_code == 403
    assert response.mimetype != "application/json"


@pytest.mark.parametrize(
    "code,path", [(c, p) for c, paths in ROLE_ENDPOINTS.items() for p in paths]
)
def test_each_role_reads_its_own_endpoints(clients, code, path):
    response = clients[code].get(path)
    assert response.status_code == 200, (code, path, response.status_code)
    assert response.mimetype == "application/json"


@pytest.mark.parametrize("code", ROLE_ENDPOINTS)
def test_roles_cannot_read_other_workspaces(clients, code):
    for path in ALL_ENDPOINTS:
        if path in ROLE_ENDPOINTS[code]:
            continue
        if path.startswith("/api/portal/") and code in {"STU-001", "PAR-001"}:
            continue
        response = clients[code].get(path)
        assert response.status_code == 403, (code, path, response.status_code)


@pytest.mark.parametrize("path", ALL_ENDPOINTS + ["/api/session"])
def test_responses_are_never_cached(clients, path):
    owner = next(c for c, paths in ROLE_ENDPOINTS.items() if path in paths or path == "/api/session")
    response = clients[owner].get(path)
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_no_secrets_are_serialized(clients):
    for code, paths in ROLE_ENDPOINTS.items():
        for path in paths + ["/api/session"]:
            body = clients[code].get(path).get_data(as_text=True)
            assert not SECRET_KEYS.search(body), (code, path)


def test_session_reports_the_signed_in_role(clients):
    expected = {
        "ADM-001": "super_admin",
        "ACA-001": "academic_admin",
        "TCH-001": "teacher",
        "STU-001": "student",
        "PAR-001": "parent",
    }
    for code, role in expected.items():
        user = clients[code].get("/api/session").get_json()["user"]
        assert (user["user_code"], user["role"]) == (code, role)


def test_unknown_academic_resource_is_denied(clients):
    assert clients["ACA-001"].get("/api/admin/academic/resources/users").status_code == 403


def test_academic_directories_include_reference_labels(clients):
    client = clients["ACA-001"]
    for resource, references in {
        "terms": {"academic_year_id": "academic_year_label"},
        "curricula": {"grade_level_id": "grade_level_label"},
        "classes": {
            "term_id": "term_label",
            "curriculum_id": "curriculum_label",
            "homeroom_teacher_id": "homeroom_teacher_label",
            "default_room_id": "default_room_label",
        },
    }.items():
        rows = client.get(f"/api/admin/academic/resources/{resource}").get_json()["rows"]
        assert rows, resource
        for row in rows:
            for id_field, label_field in references.items():
                if row[id_field] is not None:
                    assert isinstance(row[label_field], str) and row[label_field].strip()


def test_student_sees_only_their_own_report(clients):
    rows = clients["STU-001"].get("/api/portal/reports").get_json()["rows"]
    assert {row["student_code"] for row in rows} == {"STU-P01"}


def test_parent_cannot_select_an_unlinked_child(clients):
    response = clients["PAR-001"].get("/api/portal/overview?student_id=999999")
    assert response.status_code == 403


def test_parent_child_switcher_lists_only_linked_children(clients):
    data = clients["PAR-001"].get("/api/portal/overview").get_json()
    assert {child["student_code"] for child in data["children"]} == {"STU-P01", "STU-P02"}


def test_student_cannot_impersonate_another_child(clients):
    """student_id is ignored for students; they always see themselves."""
    other = clients["PAR-001"].get("/api/portal/overview").get_json()["children"]
    foreign = next(c["id"] for c in other if c["student_code"] == "STU-P02")
    data = clients["STU-001"].get(f"/api/portal/overview?student_id={foreign}").get_json()
    assert data["student"]["student_code"] == "STU-P01"


def test_report_pdf_requires_the_owner(clients):
    reports = clients["STU-001"].get("/api/portal/reports").get_json()["rows"]
    own = reports[0]["pdf_href"]
    pdf = clients["STU-001"].get(own, headers=HTML)
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF-")
    assert "no-store" in pdf.headers["Cache-Control"]
    # The teacher has no report scope for this student.
    assert clients["TCH-001"].get(own, headers=HTML).status_code == 403


def test_parent_can_download_every_linked_child_report(clients):
    """The download route re-selects the child, so each link must name its own.

    Without ?student_id the backend defaults to the first linked child and
    refuses the others, which would silently break multi-child families.
    """
    rows = clients["PAR-001"].get("/api/portal/reports").get_json()["rows"]
    assert len(rows) >= 2, "seed should link more than one child with a report"
    for row in rows:
        response = clients["PAR-001"].get(row["pdf_href"], headers=HTML)
        assert response.status_code == 200, (row["student_code"], row["pdf_href"])
        assert response.data.startswith(b"%PDF-")


def test_parent_report_link_cannot_borrow_another_family(clients):
    """A tampered student_id must not authorize a report outside the family."""
    rows = clients["PAR-001"].get("/api/portal/reports").get_json()["rows"]
    target = rows[0]
    forged = f"/portal/reports/{target['id']}.pdf?student_id=999999"
    assert clients["PAR-001"].get(forged, headers=HTML).status_code == 403


def test_page_parameter_rejects_non_ascii_digits(clients):
    """Unicode digits must be a clean 400, never a 500."""
    response = clients["ADM-001"].get("/api/admin/super/users?page=²")
    assert response.status_code == 400


def test_mutations_are_not_exposed(clients):
    for path in ALL_ENDPOINTS:
        owner = next(c for c, paths in ROLE_ENDPOINTS.items() if path in paths)
        response = clients[owner].post(path)
        # CSRF rejects first (400); a method-less route would be 405. Never 2xx.
        assert response.status_code in {400, 405}, (path, response.status_code)


def test_logout_revokes_api_access(app, accounts):
    client = sign_in(app, accounts, "TCH-001")
    assert client.get("/api/teacher/week").status_code == 200
    response = client.post(
        "/logout", data={"csrf_token": csrf(client, "/teacher/dashboard")}, headers=HTML
    )
    assert response.status_code == 303
    assert client.get("/api/teacher/week").status_code == 403


def test_reads_are_audited(clients, app):
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from app.extensions import db
    from app.models import AuditLog

    def count():
        with app.app_context(), Session(db.engine) as store:
            return store.scalar(select(func.count()).select_from(AuditLog))

    before = count()
    clients["ACA-001"].get("/api/admin/academic/parent-links")
    assert count() > before


def test_csrf_endpoint_requires_a_session(app):
    assert app.test_client().get("/api/csrf").status_code == 403


def test_csrf_token_works_only_for_its_own_session(app, accounts, clients):
    """A token minted for one browser session must not authorize another's POST."""
    token = clients["TCH-001"].get("/api/csrf").get_json()["csrf_token"]
    other = sign_in(app, accounts, "STU-001")
    rejected = other.post("/logout", data={"csrf_token": token}, headers=HTML)
    assert rejected.status_code == 400
    # The victim's session is untouched by the attempt.
    assert other.get("/api/portal/reports").status_code == 200

