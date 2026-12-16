"""Request-level portal checks against disposable synthetic publication fixtures."""

import pytest

from app.services import pdf_service as pdf
from tests.test_authentication import HTML, sign_in
from tests.test_publication_revisions import publish
from tests.test_reports_localization import ctx as report_context
from tests.test_reports_localization import family

pytest_plugins = ["tests.test_authentication"]


@pytest.fixture
def ctx(auth_app):
    return report_context.__wrapped__(auth_app)


def test_all_family_routes(ctx, monkeypatch):
    rows = publish(ctx)
    student, parent, _ = family(ctx)
    monkeypatch.setattr(pdf, "render_pdf", lambda *a, **k: b"%PDF-synthetic")
    for role, actor in (("student", student), ("parent", parent)):
        client, _ = sign_in(ctx.env, actor)
        for path in (
            f"/{role}/dashboard",
            "/portal/overview",
            "/portal/schedule",
            "/portal/attendance",
            "/portal/reports",
            f"/portal/reports/{rows[0].id}.pdf",
        ):
            own = client.get(
                path, query_string={"student_id": rows[0].student_id}, headers=HTML
            )
            assert own.status_code == 200, path
            other = client.get(
                path, query_string={"student_id": rows[1].student_id}, headers=HTML
            )
            assert other.status_code == (200 if role == "student" else 403), path
            if role == "student" and not path.endswith(".pdf"):
                assert "ATT-S1" in other.text
                assert "ATT-S2" not in other.text
        assert (
            client.get(f"/portal/reports/{rows[1].id}.pdf", headers=HTML).status_code
            == 403
        )
        reports = client.get("/portal/reports", headers=HTML)
        assert "Class rank" in reports.text and "Download PDF" in reports.text
        assert ("Child Switcher" in reports.text) == (role == "parent")


def test_pdf_requires_parent_selected_child(ctx, monkeypatch):
    from sqlalchemy.orm import Session

    from app.extensions import db
    from app.models import GuardianLink

    rows = sorted(publish(ctx), key=lambda row: row.student_id)
    _, parent, link_id = family(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        first_link = store.get(GuardianLink, link_id)
        store.add(
            GuardianLink(
                guardian_id=first_link.guardian_id,
                student_id=next(
                    row.student_id
                    for row in rows
                    if row.student_id != first_link.student_id
                ),
                relationship_kh="សាកល្បង",
                status="active",
                verified_by=ctx.admin.id,
                verified_at=ctx.env.now[0],
                verification_reference="Synthetic verification",
            )
        )
    monkeypatch.setattr(pdf, "render_pdf", lambda *a, **k: b"%PDF-synthetic")
    client, _ = sign_in(ctx.env, parent)
    first, second = rows[:2]
    assert (
        client.get(f"/portal/reports/{first.id}.pdf", headers=HTML).status_code == 200
    )
    endpoint = f"/portal/reports/{second.id}.pdf"
    assert client.get(endpoint, headers=HTML).status_code == 403
    assert (
        client.get(
            endpoint, query_string={"student_id": first.student_id}, headers=HTML
        ).status_code
        == 403
    )
    assert (
        client.get(
            endpoint, query_string={"student_id": second.student_id}, headers=HTML
        ).status_code
        == 200
    )


def test_active_term_and_switcher(auth_app):
    from sqlalchemy.orm import Session

    from app.extensions import db
    from app.models import GuardianLink
    from tests.test_attendance_workflow import (
        ctx as attendance_context,
    )
    from tests.test_attendance_workflow import (
        marks,
        open_sheet,
        path,
    )
    from tests.test_authentication import post

    active = attendance_context.__wrapped__(auth_app)
    _student, parent, link_id = family(active)
    client, _ = sign_in(active.env, parent)
    open_sheet(active)
    data = marks(
        active, status="absent", intent="draft", remark="Synthetic absence note"
    )
    assert post(active.client, path(active), data).status_code == 303
    assert "Synthetic absence note" not in client.get("/portal/attendance").text
    assert (
        post(
            active.client,
            path(active),
            marks(active, status="absent", remark="Synthetic absence note"),
        ).status_code
        == 303
    )
    assert "attendance is below 80%" in client.get("/portal/overview").text
    assert (
        "Synthetic absence note" in client.get("/portal/attendance?status=absent").text
    )
    assert (
        "Synthetic absence note"
        not in client.get("/portal/attendance?status=late").text
    )
    assert "08:00" in client.get("/portal/schedule").text
    with active.env.app.app_context(), Session(db.engine) as store, store.begin():
        first = store.get(GuardianLink, link_id)
        store.add(
            GuardianLink(
                guardian_id=first.guardian_id,
                student_id=active.ids.foreign_student,
                relationship_kh="សាកល្បង",
                status="active",
                verified_by=active.admin.id,
                verified_at=active.env.now[0],
                verification_reference="Synthetic verification",
            )
        )
    other = client.get(
        "/portal/attendance", query_string={"student_id": active.ids.foreign_student}
    )
    assert other.status_code == 200 and "Synthetic absence note" not in other.text
    assert (
        '<option value="' + str(active.ids.foreign_student) + '" selected' in other.text
    )
    assert "Synthetic absence note" in client.get("/portal/attendance").text


def test_responsive_report_and_navigation(ctx, tmp_path):
    """Measure a real Flask response at mobile and desktop widths in isolated Chromium."""
    import html
    import os
    import re
    import shutil
    import subprocess
    from pathlib import Path

    chrome = shutil.which("chromium") or shutil.which("google-chrome")
    mac_chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if not chrome and not mac_chrome.exists():
        pytest.skip("Chromium is unavailable for layout verification")
    publish(ctx)
    _, parent, _ = family(ctx)
    client, _ = sign_in(ctx.env, parent)
    pages = []
    for route in ("overview", "schedule", "attendance", "reports"):
        page = client.get("/portal/" + route, headers=HTML).text

        def local_style(match):
            return "<style>" + client.get(match[1]).get_data(as_text=True) + "</style>"

        page = re.sub(r'<link rel="stylesheet" href="([^"]+)">', local_style, page)
        for width in (360, 1280):
            pages.append(
                f'<iframe title="{route}" width="{width}" srcdoc="{html.escape(page, quote=True)}"></iframe>'
            )
    probe = tmp_path / "layout.html"
    probe.write_text(
        "".join(pages)
        + """<script>window.onload = () => {
      for (const frame of document.querySelectorAll('iframe')) {
        const doc = frame.contentDocument;
        const element = doc.documentElement;
        const controls = [...doc.querySelectorAll('select, a, button')];
        const ok = element.scrollWidth <= element.clientWidth && controls.every(control => {
          const bounds = control.getBoundingClientRect();
          return bounds.left >= 0 && bounds.right <= element.clientWidth + 1;
        });
        frame.dataset.fit = String(ok);
      }
    };</script>"""
    )
    result = subprocess.run(
        [
            chrome or str(mac_chrome),
            "--headless",
            *(["--no-sandbox", "--disable-dev-shm-usage"] if os.environ.get("CI") else []),
            "--disable-gpu",
            "--disable-background-networking",
            "--no-first-run",
            "--disable-extensions",
            "--user-data-dir=" + str(tmp_path / "browser"),
            "--dump-dom",
            probe.as_uri(),
        ],
        capture_output=True,
        text=True,
        timeout=40,
        check=True,
    )
    assert result.stdout.count('data-fit="true"') == 8


def test_unlinked_parent_all_pages(auth_app):
    from tests.test_authentication import account

    client, _ = sign_in(auth_app, account(auth_app, "parent"))
    for path in (
        "/parent/dashboard",
        "/portal/overview",
        "/portal/schedule",
        "/portal/attendance",
        "/portal/reports",
    ):
        response = client.get(path, headers=HTML)
        assert response.status_code == 200 and "No linked student" in response.text
        assert client.get(path + "?student_id=1", headers=HTML).status_code == 403
    assert client.get("/portal/reports/1.pdf", headers=HTML).status_code == 403
