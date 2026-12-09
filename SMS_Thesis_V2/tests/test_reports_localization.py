"""Scoped report delivery, renderer containment and bilingual PDF evidence."""

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy.orm import Session
from werkzeug.exceptions import Conflict, ServiceUnavailable

from app.extensions import db
from app.models import GuardianLink, GuardianProfile, StudentProfile, User
from app.services import pdf_service as pdf
from app.services import pdf_worker
from tests.test_authentication import HTML, account, sign_in
from tests.test_publication_revisions import count_audits, publish
from tests.test_publication_revisions import ctx as publication_context

pytest_plugins = ["tests.test_authentication"]
ADMIN = "/admin/academic"


@pytest.fixture
def ctx(auth_app):
    return publication_context.__wrapped__(auth_app)


def family(ctx):
    student = account(ctx.env, "student")
    parent = account(ctx.env, "parent")
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(StudentProfile, ctx.ids.student).user_id = student.id
        guardian = GuardianProfile(
            user_id=parent.id, guardian_code="PDF-P1", full_name_kh="អាណាព្យាបាលសាកល្បង"
        )
        store.add(guardian)
        store.flush()
        link = GuardianLink(
            guardian_id=guardian.id,
            student_id=ctx.ids.student,
            relationship_kh="អាណាព្យាបាល",
            status="active",
            verified_by=ctx.admin.id,
            verified_at=ctx.env.now[0],
            verification_reference="Synthetic guardian verification",
        )
        store.add(link)
        store.flush()
        key = link.id
    return student, parent, key


def test_student_parent_own_only_and_revoked_link(ctx, monkeypatch):
    rows = publish(ctx)
    student, parent, link_id = family(ctx)
    monkeypatch.setattr(
        pdf, "render_pdf", lambda *a, **k: b"%PDF-synthetic-authorized-bytes"
    )
    for actor in (student, parent):
        client, _ = sign_in(ctx.env, actor)
        assert client.get("/portal/reports", headers=HTML).status_code == 200
        assert (
            client.get(f"/portal/reports/{rows[0].id}.pdf", headers=HTML).status_code
            == 200
        )
        assert (
            client.get(f"/portal/reports/{rows[1].id}.pdf", headers=HTML).status_code
            == 403
        )
        assert (
            client.get(f"{ADMIN}/reports/{rows[0].id}.pdf", headers=HTML).status_code
            == 403
        )
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        row = store.get(GuardianLink, link_id)
        row.status = "revoked"
        row.revoked_at = ctx.env.now[0]
    assert (
        client.get(f"/portal/reports/{rows[0].id}.pdf", headers=HTML).status_code == 403
    )
    assert "ATT-S1" not in client.get("/portal/reports", headers=HTML).text
    assert count_audits(ctx, "REPORT_CARD_DOWNLOADED") == 2


@pytest.mark.parametrize("change", ["guardian", "account", "expiry"])
def test_access_rechecked_after_render(ctx, monkeypatch, change):
    rows = publish(ctx)
    _, parent, link_id = family(ctx)
    client, _ = sign_in(ctx.env, parent)

    def render(*args, **kwargs):
        with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
            if change == "guardian":
                row = store.get(GuardianLink, link_id)
                row.status = "revoked"
                row.revoked_at = ctx.env.now[0]
            elif change == "account":
                store.get(User, parent.id).is_active = False
            else:
                ctx.env.now[0] += __import__("datetime").timedelta(minutes=21)
        return b"%PDF-must-not-be-released"

    monkeypatch.setattr(pdf, "render_pdf", render)
    response = client.get(f"/portal/reports/{rows[0].id}.pdf", headers=HTML)
    assert response.status_code == 403
    assert b"must-not-be-released" not in response.data
    assert count_audits(ctx, "REPORT_CARD_DOWNLOADED") == 0


def test_snapshot_stays_stable_after_identity_changes_and_archival(ctx, monkeypatch):
    rows = publish(ctx)
    student, _, _ = family(ctx)
    captured = []
    monkeypatch.setattr(
        pdf,
        "render_pdf",
        lambda html, **kwargs: captured.append(html) or b"%PDF-stable",
    )
    client, _ = sign_in(ctx.env, student)
    assert (
        client.get(f"/portal/reports/{rows[0].id}.pdf", headers=HTML).status_code == 200
    )
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        row = store.get(StudentProfile, ctx.ids.student)
        row.full_name_kh = "ឈ្មោះថ្មី"
        row.full_name_en = "Changed live name"
        row.is_active = False
        row.deleted_at = ctx.env.now[0]
    assert (
        client.get(f"/portal/reports/{rows[0].id}.pdf", headers=HTML).status_code == 200
    )
    assert captured[0] == captured[1]
    assert "Changed live name" not in captured[1]


def test_teacher_superadmin_unlinked_and_anonymous_no_render(ctx, monkeypatch):
    from tests.test_authentication import enrolled

    rows = publish(ctx)

    def forbidden(*args, **kwargs):
        raise AssertionError("Unauthorized renderer invocation")

    monkeypatch.setattr(pdf, "render_pdf", forbidden)
    _, super_client, _ = enrolled(ctx.env, "super_admin")
    parent_client, _ = sign_in(ctx.env, account(ctx.env, "parent"))
    for client in (ctx.client, super_client, parent_client):
        assert (
            client.get(f"/portal/reports/{rows[0].id}.pdf", headers=HTML).status_code
            == 403
        )
        assert (
            client.get(
                f"{ADMIN}/classes/{ctx.ids.section}/reports.zip", headers=HTML
            ).status_code
            == 403
        )
    assert (
        ctx.env.app.test_client()
        .get(f"/portal/reports/{rows[0].id}.pdf", headers=HTML)
        .status_code
        == 302
    )


def test_zip_names_scope_audit_and_private_headers(ctx, monkeypatch):
    rows = publish(ctx)
    monkeypatch.setattr(
        pdf, "render_pdf", lambda html, **kwargs: b"%PDF-synthetic-batch"
    )
    response = ctx.admin_client.get(
        f"{ADMIN}/classes/{ctx.ids.section}/reports.zip", headers=HTML
    )
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "private, no-store"
    with ZipFile(BytesIO(response.data)) as archive:
        assert archive.namelist() == [f"report-{rows[0].id}-r1.pdf"]
    assert count_audits(ctx, "REPORT_CARD_DOWNLOADED") == 1
    monkeypatch.setattr(pdf, "MAX_BATCH", 0)
    assert (
        ctx.admin_client.get(
            f"{ADMIN}/classes/{ctx.ids.section}/reports.zip", headers=HTML
        ).status_code
        == 409
    )


@pytest.mark.parametrize("batch", [False, True])
def test_renderer_or_audit_failure_releases_no_bytes(ctx, monkeypatch, batch):
    rows = publish(ctx)
    path = (
        f"{ADMIN}/classes/{ctx.ids.section}/reports.zip"
        if batch
        else f"{ADMIN}/reports/{rows[0].id}.pdf"
    )

    def failed(*args, **kwargs):
        raise ServiceUnavailable()

    monkeypatch.setattr(pdf, "render_pdf", failed)
    assert ctx.admin_client.get(path, headers=HTML).status_code == 503
    assert count_audits(ctx, "REPORT_CARD_DOWNLOADED") == 0
    monkeypatch.setattr(pdf, "render_pdf", lambda *a, **k: b"%PDF-never-release")

    def audit_failure(*args, **kwargs):
        raise RuntimeError("injected release audit failure")

    monkeypatch.setattr(pdf, "log_audit", audit_failure)
    with pytest.raises(RuntimeError, match="injected"):
        ctx.admin_client.get(path, headers=HTML)
    assert count_audits(ctx, "REPORT_CARD_DOWNLOADED") == 0


def template(name, **values):
    env = Environment(
        loader=FileSystemLoader(str(Path("app/templates").resolve())),
        autoescape=select_autoescape(),
    )
    return env.get_template(name).render(number=pdf.display, **values)


def short_html():
    return template(
        "pdf/report_card_short.html",
        school={"name_kh": "សាលាគំរូ", "name_en": "Demonstration School"},
        student={
            "name_kh": "សុភ័ក្រ្ត ស្រីពេជ្រ ១២៣",
            "name_en": "Synthetic Student <script>alert(1)</script>",
            "code": "DEMO-001",
        },
        course={
            "name_kh": "ភាសាអង់គ្លេស",
            "name_en": "English Level 1",
            "term": "Demonstration intake",
        },
        marks=[
            {
                "name": "ការប្រឡង / Examination",
                "score": "18",
                "maximum": "20",
                "weight": "100",
            }
        ],
        final_percentage="90",
        grade="Pass",
        completion="Completed (synthetic example)",
    )


def test_local_khmer_fonts_and_short_template_render(tmp_path):
    html = short_html()
    assert "&lt;script&gt;" in html and "<script>" not in html
    result = pdf.render_pdf(html)
    assert result.startswith(b"%PDF-") and len(result) > 10000
    assert set(pdf_worker.FONT_HASHES) == {
        "NotoSansKhmer-Regular.ttf",
        "NotoSansKhmer-Bold.ttf",
    }
    (tmp_path / "sample-short.pdf").write_bytes(result)


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "http://127.0.0.1:5432/",
        "http://169.254.169.254/latest/meta-data/",
        "https://example.invalid/font.ttf",
        "sms-font:///../config.py",
        "sms-font:///%2e%2e/config.py",
        "data:image/png;base64,AAAA",
    ],
)
def test_pdf_resource_allowlist_rejects_arbitrary_urls(url):
    with pytest.raises(ValueError, match="resource"):
        pdf_worker.render(short_html().replace("</body>", f'<img src="{url}"></body>'))


def test_worker_input_timeout_and_failure_bounds(monkeypatch):
    import subprocess

    with pytest.raises(Conflict):
        pdf.render_pdf("x" * (pdf.MAX_HTML + 1))

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("renderer", 15)

    monkeypatch.setattr(pdf, "_execute_worker", timeout)
    with pytest.raises(ServiceUnavailable):
        pdf.render_pdf(short_html())

    def failure(*args, **kwargs):
        return SimpleNamespace(returncode=1, stdout=b"%PDF-partial")

    monkeypatch.setattr(pdf, "_execute_worker", failure)
    with pytest.raises(ServiceUnavailable):
        pdf.render_pdf(short_html())


def test_worker_receives_no_application_secrets(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "synthetic-do-not-forward")
    monkeypatch.setenv("DATABASE_URL", "synthetic-do-not-forward")

    def inspect(payload, timeout, env):
        assert "SECRET_KEY" not in env and "DATABASE_URL" not in env
        assert timeout == 15 and isinstance(payload, bytes)
        return SimpleNamespace(returncode=0, stdout=b"%PDF-test")

    monkeypatch.setattr(pdf, "_execute_worker", inspect)
    assert pdf.render_pdf(short_html()) == b"%PDF-test"


def test_renderer_page_limit():
    html = short_html().replace(
        "</body>",
        '<div style="break-before:page">Synthetic continuation</div>' * 9 + "</body>",
    )
    with pytest.raises(ValueError, match="page limit"):
        pdf_worker.render(html)


@pytest.mark.parametrize("symlink", [False, True])
def test_missing_or_symlink_font_fails_closed(tmp_path, monkeypatch, symlink):
    import shutil

    for name in pdf_worker.FONT_HASHES:
        source = pdf_worker.FONT_ROOT / name
        if symlink:
            (tmp_path / name).symlink_to(source)
        elif name.endswith("Regular.ttf"):
            shutil.copyfile(source, tmp_path / name)
    monkeypatch.setattr(pdf_worker, "FONT_ROOT", tmp_path)
    with pytest.raises((ValueError, FileNotFoundError)):
        pdf_worker.render(short_html())


def test_changed_template_contract_blocks_instead_of_rewriting_history(
    ctx, monkeypatch
):
    rows = publish(ctx)
    monkeypatch.setattr(pdf, "report_contract", lambda: {"template_digest": "changed"})

    def forbidden(*args, **kwargs):
        raise AssertionError("A changed template must not render an old report")

    monkeypatch.setattr(pdf, "render_pdf", forbidden)
    assert (
        ctx.admin_client.get(
            f"{ADMIN}/reports/{rows[0].id}.pdf", headers=HTML
        ).status_code
        == 409
    )
    assert count_audits(ctx, "REPORT_CARD_DOWNLOADED") == 0


def test_pdf_preserves_full_subject_precision_at_rounding_boundary():
    from decimal import Decimal

    subject = SimpleNamespace(
        name_kh="គំរូ",
        name_en="Example",
        coefficient=Decimal(1),
        average=Decimal("54.99500000000000000000"),
        assessment_snapshot=[
            {"subject_average_exact": "54.99499999999999999999999999"}
        ],
    )
    assert pdf.display(pdf.subject_view(subject).average) == "54.99"
    assert pdf.display(subject.average) == "55.00"


@pytest.mark.parametrize("exact", ["invalid", "NaN", "Infinity", "100.01", "-1", None])
def test_pdf_rejects_invalid_exact_subject_snapshot(exact):
    subject = SimpleNamespace(assessment_snapshot=[{"subject_average_exact": exact}])
    with pytest.raises(Conflict, match="exact subject snapshot"):
        pdf.subject_view(subject)
