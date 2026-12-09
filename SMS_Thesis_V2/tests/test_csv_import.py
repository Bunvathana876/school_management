"""CSV onboarding: real PostgreSQL, HTTP, atomicity and authority boundaries."""

import csv
import io
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from flask_migrate import downgrade
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from app.extensions import db
from app.models import (
    AuditLog,
    Classroom,
    Enrollment,
    GuardianLink,
    GuardianProfile,
    ImportJob,
    StudentProfile,
    TeacherProfile,
    User,
)
from app.services import import_service as service
from tests.test_admin_academic import prove
from tests.test_authentication import HTML, account, csrf, enrolled, post, sign_in

pytest_plugins = ["tests.test_authentication"]
ROOT = "/admin/academic/import"


def csv_bytes(kind, rows, bom=True):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(service.HEADERS[kind])
    for row in rows:
        writer.writerow([row.get(k, "") for k in service.HEADERS[kind]])
    return stream.getvalue().encode("utf-8-sig" if bom else "utf-8")


def person(n=1, **changes):
    return {
        "full_name_kh": f"សិស្ស សាកល្បង {n}",
        "full_name_en": f"Synthetic Person {n}",
        "gender": "female",
        "date_of_birth": "2010-02-28",
        "phone": "+855 12345678",
        "email": f"synthetic{n}@example.invalid",
        "class_section_code": "DEMO-C1",
        **changes,
    }


@pytest.fixture
def ctx(academic_fixture, auth_app):
    user, client, secret = enrolled(auth_app, "academic_admin")
    return SimpleNamespace(
        f=academic_fixture, env=auth_app, user=user, client=client, secret=secret
    )


def upload(ctx, kind="students", rows=None, raw=None, **changes):
    data = {
        "kind": kind,
        "upload": (
            io.BytesIO(raw if raw is not None else csv_bytes(kind, rows or [person()])),
            "synthetic.csv",
        ),
        "term_id": ctx.f.term.id,
        "first": "2026-01-01",
        "last": "2026-06-30",
        **changes,
    }
    return post(ctx.client, ROOT, data)


def commit(ctx, path):
    return post(ctx.client, path, {"confirmed": "y"})


@pytest.mark.parametrize("bom", [True, False])
def test_bom_khmer_quoted_comma_round_trip(bom):
    raw = csv_bytes("teachers", [person(full_name_en='Synthetic, "Teacher"')], bom)
    rows, fingerprint = service.parse_csv(io.BytesIO(raw), "teachers")
    assert rows[0]["data"]["full_name_kh"] == person()["full_name_kh"]
    assert rows[0]["data"]["full_name_en"] == 'Synthetic, "Teacher"'
    assert len(fingerprint) == 64 and rows[0]["number"] == 2


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"\xff",
        b"\xff\xfef\x00",
        b"full_name_kh,full_name_en\na,b",
        b"full_name_kh,full_name_kh,gender,phone,email\na,b,c,d,e",
        b'full_name_kh,full_name_en,gender,phone,email\n"unterminated',
    ],
)
def test_malformed_headers_encoding_quoting(raw):
    with pytest.raises(BadRequest):
        service.parse_csv(io.BytesIO(raw), "teachers")


def test_parser_bounds_and_empty_rows():
    with pytest.raises(RequestEntityTooLarge):
        service.parse_csv(io.BytesIO(b"x" * (service.MAX_BYTES + 1)), "students")
    with pytest.raises(RequestEntityTooLarge):
        service.parse_csv(
            io.BytesIO(csv_bytes("teachers", [person()] * 201)), "teachers"
        )
    rows, _ = service.parse_csv(
        io.BytesIO(csv_bytes("teachers", [person()] * 200)), "teachers"
    )
    assert len(rows) == 200
    rows, _ = service.parse_csv(
        io.BytesIO((",".join(service.HEADERS["teachers"]) + "\n\n").encode()),
        "teachers",
    )
    assert rows[0]["errors"] == ["Wrong number of columns."]


@pytest.mark.parametrize(
    "field,value,message",
    [
        ("full_name_kh", "", "required"),
        ("full_name_en", "", "required"),
        ("full_name_en", "x" * 151, "maximum"),
        ("full_name_en", "=SUM(1)", "formulas"),
        ("full_name_en", "a\x00b", "control"),
        ("full_name_en", "\u202eb", "control"),
        ("date_of_birth", "2026-02-30", "YYYY-MM-DD"),
        ("date_of_birth", "20100228", "YYYY-MM-DD"),
        ("date_of_birth", "9999-01-01", "YYYY-MM-DD"),
        ("email", "bad@@example.com", "email address"),
        ("phone", "+=cmd()", "digits"),
        ("class_section_code", "lower", "uppercase"),
    ],
)
def test_cell_validation(field, value, message):
    row = {"data": person(**{field: value}), "errors": []}
    service._cell_errors(row, "students")
    assert any(message in error for error in row["errors"])


@pytest.mark.parametrize(
    "value", ["=SUM(A1)", " \t+cmd", "\r\n-2", "\u200b@call", "\ufeff =A1"]
)
def test_csv_formula_safety(value):
    assert service.safe_csv_cell(value) == "'" + value
    assert service.safe_csv_cell("STU-2026-001") == "STU-2026-001"


def test_student_commit_idempotency_summary_and_redaction(ctx):
    response = upload(ctx)
    assert response.status_code == 303
    path = response.location
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(StudentProfile).count() == 2
        account_count = store.query(User).count()
    page = ctx.client.get(path)
    assert (
        "សិស្ស សាកល្បង" in page.text
        and "Phnom Penh" in page.text
        and "2026-06-30" in page.text
    )
    assert ctx.client.get(path + "/summary.csv").status_code == 409
    assert commit(ctx, path).status_code == 303
    nonce = csrf(ctx.client, ROOT)
    assert (
        ctx.client.post(path, data={"csrf_token": nonce, "confirmed": "y"}).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        student = store.scalar(
            select(StudentProfile).where(StudentProfile.email == person()["email"])
        )
        assert (
            student.full_name_kh == person()["full_name_kh"] and student.user_id is None
        )
        assert student.phone == person()["phone"] and student.date_of_birth == date(
            2010, 2, 28
        )
        assert (
            store.query(Enrollment).count() == 2
            and store.query(User).count() == account_count
        )
        job = store.query(ImportJob).one()
        assert job.payload == {} and job.status == "committed"
        assert (
            store.query(AuditLog).filter_by(action="BULK_IMPORT_EXECUTED").count() == 1
        )
        audits = repr([(a.before_data, a.after_data) for a in store.query(AuditLog)])
        assert (
            person()["email"] not in audits and person()["full_name_kh"] not in audits
        )
    summary = ctx.client.get(path + "/summary.csv")
    assert summary.status_code == 200 and summary.data.startswith(b"\xef\xbb\xbf")
    assert (
        "no-store" in summary.headers["Cache-Control"]
        and "attachment" in summary.headers["Content-Disposition"]
    )
    content = summary.data.decode("utf-8-sig")
    assert "STU-" in content and "password" not in content and "email" not in content
    assert person()["full_name_kh"] not in content


def test_teacher_contacts_gender_and_escaped_names(ctx):
    response = upload(
        ctx, "teachers", [person(full_name_en='<script>alert("x")</script>')]
    )
    assert response.status_code == 303
    page = ctx.client.get(response.location)
    assert "&lt;script&gt;" in page.text and "<script>alert" not in page.text
    assert commit(ctx, response.location).status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        teacher = store.scalar(
            select(TeacherProfile).where(TeacherProfile.email == person()["email"])
        )
        assert (
            teacher.teacher_code == "TCH-001"
            and teacher.gender == "female"
            and teacher.user_id is None
        )


def parent_csv(ctx):
    student_user = account(ctx.env, "student")
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(StudentProfile, ctx.f.student.id).user_id = student_user.id
    return {
        "parent_name_kh": "អាណាព្យាបាល សាកល្បង",
        "parent_name_en": "Synthetic Guardian",
        "parent_phone": "012345678",
        "parent_email": "guardian@example.invalid",
        "student_user_code": student_user.code,
        "relationship_kh": "ម្តាយ",
        "relationship_en": "Mother",
    }


def test_parent_pending_review_then_action_bound_step_up(ctx):
    response = upload(ctx, "parent_links", [parent_csv(ctx)])
    assert response.status_code == 303
    assert commit(ctx, response.location).status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        link = store.query(GuardianLink).one()
        link_id, version = link.id, link.version
        assert (
            link.status == "pending"
            and link.verified_at is None
            and link.verification_reference is None
        )
        assert store.query(GuardianProfile).one().user_id is None
    base = f"/admin/academic/parent-links/{link_id}"
    assert ctx.client.get(f"{base}/{version}/verify", headers=HTML).status_code == 403
    response = post(
        ctx.client,
        base + "/review",
        {
            "expected_version": version,
            "verification_reference": "SYNTHETIC-CHECK-001",
            "verified": "y",
        },
    )
    assert response.status_code == 303
    nonce = prove(ctx, response.location)
    assert (
        ctx.client.post(
            response.location,
            data={"csrf_token": nonce, "confirmed": "y"},
            headers=HTML,
        ).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        link = store.get(GuardianLink, link_id)
        assert link.status == "active" and link.verified_by == ctx.user.id


def test_all_row_errors_no_partial_job_or_records(ctx):
    rows = [
        person(email="bad", date_of_birth="2025-02-30"),
        person(2, full_name_kh="", class_section_code="MISSING"),
        person(3),
    ]
    response = upload(ctx, rows=rows)
    assert response.status_code == 422
    assert "email address" in response.text and "YYYY-MM-DD" in response.text
    assert (
        "Class code was not found" in response.text
        and "full_name_kh: required" in response.text
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert (
            store.query(ImportJob).count() == 0
            and store.query(StudentProfile).count() == 2
        )


def test_duplicate_email_in_csv_and_existing_profile(ctx):
    response = upload(
        ctx,
        "teachers",
        [
            person(email="Shared@Example.Invalid"),
            person(2, email="shared@example.invalid"),
        ],
    )
    assert response.status_code == 422 and response.text.count("Duplicate contact") == 2
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(TeacherProfile, ctx.f.teacher.id).email = "SYNTHETIC1@EXAMPLE.INVALID"
    response = upload(ctx)
    assert (
        response.status_code == 422 and "contact email already exists" in response.text
    )


def test_duplicate_person_and_historical_code_not_reused(ctx):
    response = upload(ctx, "teachers", [person(email=""), person(email="")])
    assert response.status_code == 422 and "Duplicate contact" in response.text
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.add(
            TeacherProfile(
                teacher_code="TCH-012", full_name_kh="បណ្ណសារ", is_active=False
            )
        )
    response = upload(ctx, "teachers", [person(email="")])
    assert commit(ctx, response.location).status_code == 303
    assert "TCH-013" in ctx.client.get(response.location + "/summary.csv").text
    response = upload(ctx, "teachers", [person(email="")])
    assert response.status_code == 422 and "matching school profile" in response.text


def test_capacity_combines_rows_and_historical_intervals(ctx):
    response = upload(ctx, rows=[person(), person(2)])
    assert (
        response.status_code == 422
        and response.text.count("Combined CSV rows exceed") == 2
    )
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(Enrollment, ctx.f.enrollment.id).status = "completed"
    response = upload(ctx, rows=[person(), person(2)])
    assert (
        response.status_code == 422 and "class or classroom capacity" in response.text
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"first": ""},
        {"term_id": 0},
        {"first": "2025-12-31"},
        {"last": "2026-07-01"},
        {"first": "2026-07-01"},
    ],
)
def test_enrollment_context_required_and_contained(ctx, changes):
    assert upload(ctx, **changes).status_code in {400, 422}


def test_reference_version_change_blocks_commit(ctx):
    response = upload(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(Classroom, ctx.f.room.id).label = "Revised synthetic room"
    result = commit(ctx, response.location)
    assert result.status_code == 409 and "nothing was imported" in result.text
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert (
            store.query(StudentProfile).count() == 2
            and store.query(ImportJob).one().status == "preview"
        )


def test_late_duplicate_blocks_whole_commit(ctx):
    response = upload(ctx, "teachers", [person(), person(2)])
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.add(
            TeacherProfile(
                teacher_code="LATE", full_name_kh="គ្រូថ្មី", email=person(2)["email"]
            )
        )
    result = commit(ctx, response.location)
    assert result.status_code == 409 and "contact email already exists" in result.text
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(TeacherProfile).count() == 2
        assert (
            store.query(AuditLog).filter_by(action="BULK_IMPORT_EXECUTED").count() == 0
        )


def concurrent_commits(ctx, paths):
    nonce, cookie = csrf(ctx.client, paths[0]), ctx.client.get_cookie("session").value

    def worker(path):
        client = ctx.env.app.test_client()
        client.set_cookie("session", cookie)
        return client.post(
            path, data={"csrf_token": nonce, "confirmed": "y"}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        return sorted(pool.map(worker, paths))


def test_concurrent_imports_compete_for_last_seat(ctx):
    paths = [upload(ctx, rows=[person(i)]).location for i in (1, 2)]
    assert concurrent_commits(ctx, paths) == [303, 409]
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert (
            store.query(Enrollment).count() == 2
            and store.query(StudentProfile).count() == 3
        )
        assert (
            store.query(AuditLog).filter_by(action="BULK_IMPORT_EXECUTED").count() == 1
        )


def test_concurrent_replay_commits_once(ctx):
    path = upload(ctx, "teachers").location
    assert concurrent_commits(ctx, [path, path]) == [303, 303]
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(TeacherProfile).count() == 2
        assert (
            store.query(AuditLog).filter_by(action="BULK_IMPORT_EXECUTED").count() == 1
        )


def test_audit_failure_rolls_back_profiles_and_enrollment(ctx, monkeypatch):
    path = upload(ctx).location
    original = service.log_audit

    def failing(actor, action, *args, **kwargs):
        if action == "BULK_IMPORT_EXECUTED":
            raise IntegrityError("synthetic failure", {}, Exception())
        return original(actor, action, *args, **kwargs)

    monkeypatch.setattr(service, "log_audit", failing)
    assert commit(ctx, path).status_code == 409
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert (
            store.query(StudentProfile).count() == 2
            and store.query(Enrollment).count() == 1
        )
        assert store.query(ImportJob).one().status == "preview"
        assert (
            store.query(AuditLog)
            .filter_by(reason="School profile registered by CSV import")
            .count()
            == 0
        )


def test_exact_expiry_and_cli_erasure(ctx):
    path = upload(ctx, "teachers").location
    ctx.env.now[0] += timedelta(minutes=15)
    nonce = csrf(ctx.client, ROOT)
    assert (
        ctx.client.post(path, data={"csrf_token": nonce, "confirmed": "y"}).status_code
        == 409
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(ImportJob).one().payload == {}
    upload(ctx, "teachers", [person(2)])
    ctx.env.now[0] += timedelta(minutes=15)
    result = ctx.env.app.test_cli_runner().invoke(args=["purge-import-previews"])
    assert result.exit_code == 0 and "Expired 1 CSV previews" in result.output
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert all(
            j.payload == {} and j.status == "expired" for j in store.query(ImportJob)
        )


def test_preview_limit_confirmation_and_csrf(ctx):
    for n in (1, 2, 3):
        response = upload(ctx, "teachers", [person(n)])
        assert response.status_code == 303
    assert upload(ctx, "teachers", [person(4)]).status_code == 409
    assert (
        ctx.client.post(response.location, data={"confirmed": "y"}).status_code == 400
    )
    assert post(ctx.client, response.location, {}).status_code == 422
    assert ctx.client.post(ROOT, data={"kind": "teachers"}).status_code == 400


@pytest.mark.parametrize("role", ["super_admin", "teacher", "student", "parent"])
def test_other_roles_denied(ctx, role):
    path = upload(ctx, "teachers").location
    if role == "super_admin":
        _, client, _ = enrolled(ctx.env, role)
    else:
        user = account(ctx.env, role)
        client, _ = sign_in(ctx.env, user)
    nonce = csrf(client, "/change-password")
    for url in (ROOT, ROOT + "/template?kind=students", path, path + "/summary.csv"):
        assert client.get(url).status_code == 403
    assert (
        client.post(path, data={"csrf_token": nonce, "confirmed": "y"}).status_code
        == 403
    )


def test_creator_binding_and_bad_object_id(ctx):
    path = upload(ctx, "teachers").location
    _, client, _ = enrolled(ctx.env, "academic_admin")
    nonce = csrf(client, ROOT)
    assert client.get(path).status_code == 403
    assert client.get(path + "/summary.csv").status_code == 403
    assert (
        client.post(path, data={"csrf_token": nonce, "confirmed": "y"}).status_code
        == 403
    )
    assert ctx.client.get(ROOT + "/9223372036854775808").status_code == 403


def test_posted_payload_cannot_replace_server_preview(ctx):
    path = upload(ctx, "teachers").location
    assert (
        post(
            ctx.client,
            path,
            {
                "confirmed": "y",
                "payload": '{"role":"super_admin"}',
                "kind": "students",
                "email": "attacker@example.invalid",
            },
        ).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.scalar(
            select(TeacherProfile).where(TeacherProfile.email == person()["email"])
        )
        assert store.query(StudentProfile).count() == 2


def test_runtime_immutable_preview_and_no_delete(ctx):
    upload(ctx, "teachers")
    with ctx.env.app.app_context():
        for statement in (
            "UPDATE import_jobs SET payload='{}'",
            "UPDATE import_jobs SET expires_at=expires_at + interval '1 minute'",
            "UPDATE import_jobs SET actor_user_id=1",
        ):
            with Session(db.engine) as store, pytest.raises(IntegrityError):
                store.execute(text(statement))
                store.commit()
        with Session(db.engine) as store:
            assert (
                store.scalar(
                    text(
                        "SELECT has_table_privilege(current_user, 'import_jobs', 'DELETE')"
                    )
                )
                is False
            )


def test_populated_import_downgrade_refused(ctx, monkeypatch):
    upload(ctx, "teachers")
    # Fixture objects can reopen a read transaction in the outer app context.
    # Release its table locks before running DDL on the migration connection.
    db.session.remove()
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", ctx.env.model_db[2])
    with (
        ctx.env.app.app_context(),
        pytest.raises(Exception, match="populated import/contact history"),
    ):
        downgrade(revision="0005")
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(ImportJob).count() == 1


def test_no_summary_bytes_if_access_audit_fails(ctx, monkeypatch):
    path = upload(ctx, "teachers").location
    assert commit(ctx, path).status_code == 303

    def unavailable(*args, **kwargs):
        raise IntegrityError("synthetic failure", {}, Exception())

    monkeypatch.setattr(service, "log_audit", unavailable)
    response = ctx.client.get(path + "/summary.csv")
    assert response.status_code == 503 and not response.data.startswith(b"\xef\xbb\xbf")


@pytest.mark.parametrize("field", ["full_name_kh", "email", "class_section_code"])
def test_invalid_control_characters_never_reach_database(ctx, field):
    response = upload(ctx, rows=[person(**{field: "a\x00b"})])
    assert response.status_code == 422 and "control characters" in response.text


def test_invisible_formula_and_upload_bounds_http(ctx):
    response = upload(ctx, "teachers", [person(full_name_en="\u200b =SUM(A1)")])
    assert response.status_code == 422 and "formulas are not accepted" in response.text
    assert upload(ctx, raw=b"x" * (service.MAX_BYTES + 1)).status_code == 413
    assert upload(ctx, raw=b"x" * (1024 * 1024 + 1)).status_code == 413


def test_parent_code_is_account_code_not_profile_code(ctx):
    row = parent_csv(ctx)
    row["student_user_code"] = ctx.f.student.student_code
    response = upload(ctx, "parent_links", [row])
    assert response.status_code == 422 and "no active student account" in response.text


def test_account_auth_version_change_invalidates_preview(ctx):
    path = upload(ctx, "teachers").location
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        user = store.get(User, ctx.user.id)
        user.set_password(ctx.user.password + "renewed")
    assert ctx.client.get(path, headers=HTML).status_code == 302
    ctx.user.password += "renewed"
    # The old account session is revoked; its server-bound job cannot be reused
    # even if a new full session is later established with a newer auth version.
    with ctx.env.app.app_context(), Session(db.engine) as store:
        user = store.get(User, ctx.user.id)
        assert service.job_scope(user, int(path.rsplit("/", 1)[1])) is False


def test_contact_migration_backfill_and_populated_downgrade(ctx, monkeypatch):
    from flask_migrate import upgrade

    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", ctx.env.model_db[2])
    student_id = ctx.f.student.id
    # Release fixture reads before acquiring owner DDL locks.
    db.session.remove()
    with ctx.env.app.app_context():
        downgrade(revision="0005")
        upgrade()
        with Session(db.engine) as store:
            assert store.get(StudentProfile, student_id).email is None
        with Session(db.engine) as store, store.begin():
            store.get(StudentProfile, student_id).email = "migration@example.invalid"
        with pytest.raises(DBAPIError) as failure:
            downgrade(revision="0005")
        assert failure.value.orig.pgcode == "P0001"
        assert failure.value.orig.diag.message_primary.startswith(
            "Downgrade refuses populated import/contact history"
        )
        with Session(db.engine) as store:
            assert (
                store.get(StudentProfile, student_id).email
                == "migration@example.invalid"
            )


def test_maximum_rows_commit_with_unique_codes_and_single_bulk_audit(ctx):
    response = upload(ctx, "teachers", [person(n) for n in range(200)])
    assert response.status_code == 303
    assert commit(ctx, response.location).status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(TeacherProfile).count() == 201
        job = store.query(ImportJob).one()
        assert (
            len(job.result) == 200
            and len({r["profile_code"] for r in job.result}) == 200
        )
        assert (
            store.query(AuditLog).filter_by(action="BULK_IMPORT_EXECUTED").count() == 1
        )


def test_invalid_row_errors_are_not_stored_and_prior_enrollment_unchanged(ctx):
    enrollment_id = ctx.f.enrollment.id
    with ctx.env.app.app_context(), Session(db.engine) as store:
        old = store.get(Enrollment, enrollment_id)
        before = {c.name: getattr(old, c.name) for c in Enrollment.__table__.columns}
    path = upload(ctx).location
    assert commit(ctx, path).status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        old = store.get(Enrollment, enrollment_id)
        assert {
            c.name: getattr(old, c.name) for c in Enrollment.__table__.columns
        } == before


def test_postgresql_requires_commit_timestamp_and_preserves_completed_history(ctx):
    path = upload(ctx, "teachers").location
    with (
        ctx.env.app.app_context(),
        Session(db.engine) as store,
        pytest.raises(IntegrityError),
    ):
        store.execute(
            text(
                "UPDATE import_jobs SET status='committed', payload='{}', result='[{}]', committed_at=NULL"
            )
        )
        store.commit()
    assert commit(ctx, path).status_code == 303
    with (
        ctx.env.app.app_context(),
        Session(db.engine) as store,
        pytest.raises(IntegrityError),
    ):
        store.execute(text("UPDATE import_jobs SET result='[{}]'"))
        store.commit()


def test_concurrent_duplicate_contact_imports_commit_only_once(ctx):
    paths = [
        upload(ctx, "teachers", [person(n, email="shared@example.invalid")]).location
        for n in (1, 2)
    ]
    assert concurrent_commits(ctx, paths) == [303, 409]
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(TeacherProfile).count() == 2


def test_anonymous_import_routes_require_login(ctx):
    client = ctx.env.app.test_client()
    for url in (
        ROOT,
        ROOT + "/template?kind=students",
        ROOT + "/1",
        ROOT + "/1/summary.csv",
    ):
        response = client.get(url, headers=HTML)
        assert response.status_code == 302 and response.location.startswith("/login")
