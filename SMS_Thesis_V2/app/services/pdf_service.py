"""Authorized snapshots -> isolated local-font renderer -> recheck/audit -> bytes."""

import hashlib
import os
import subprocess
import sys
import time
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from importlib.metadata import version
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZipFile
from zoneinfo import ZoneInfo

from flask import Response, render_template
from sqlalchemy import select
from sqlalchemy.orm import Session
from werkzeug.exceptions import Conflict, Forbidden, ServiceUnavailable

from app.extensions import db
from app.models import ResultPublication, TermResult, TermResultSubject
from app.security import policies
from app.services import grading_service as grading
from app.services.audit_service import log_audit

MAX_BATCH = 30
MAX_ARCHIVE = 32 * 1024 * 1024
MAX_HTML = 262144
MAX_PDF = 8 * 1024 * 1024
WORKER = Path(__file__).with_name("pdf_worker.py")


def report_contract():
    root = Path(__file__).resolve().parents[1]
    assets = [
        root / "templates/pdf/report_card_k12.html",
        root / "templates/pdf/_style_v1.html",
        WORKER,
        Path(__file__),
    ]
    assets += [
        root / "static/fonts" / name
        for name in ("NotoSansKhmer-Regular.ttf", "NotoSansKhmer-Bold.ttf")
    ]
    fingerprint = hashlib.sha256(
        b"".join(hashlib.sha256(p.read_bytes()).digest() for p in assets)
    ).hexdigest()
    return {
        "template_digest": fingerprint,
        "renderer_version": "WeasyPrint " + version("weasyprint"),
    }


def display(value):
    if value is None:
        return "N/A"
    return format(
        Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), ".2f"
    )


def _execute_worker(payload, timeout, env):
    started = time.monotonic()
    process = subprocess.Popen(
        [sys.executable, "-I", str(WORKER)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=env,
    )
    try:
        first = True
        while True:
            remaining = timeout - (time.monotonic() - started)
            if remaining <= 0:
                raise subprocess.TimeoutExpired("PDF worker", timeout)
            try:
                output, _ = process.communicate(
                    input=payload if first else None, timeout=min(0.1, remaining)
                )
                return subprocess.CompletedProcess(
                    "PDF worker", process.returncode, output
                )
            except subprocess.TimeoutExpired:
                first = False
                if sys.platform == "darwin":
                    usage = subprocess.run(
                        ["/bin/ps", "-o", "rss=", "-p", str(process.pid)],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL,
                        timeout=1,
                        check=False,
                    )
                    if (
                        usage.returncode == 0
                        and int(usage.stdout.strip() or b"0") > 512 * 1024
                    ):
                        raise OSError("PDF memory bound exceeded")
    finally:
        if process.poll() is None:
            process.kill()
        process.communicate()


def render_pdf(html, *, timeout=15):
    payload = html.encode("utf-8")
    if len(payload) > MAX_HTML:
        raise Conflict("Report content exceeds the supported size.")
    # Child inherits neither database credentials nor application/MFA secrets.
    env = {
        key: os.environ[key]
        for key in ("PATH", "LANG", "LC_ALL", "DYLD_FALLBACK_LIBRARY_PATH")
        if key in os.environ
    }
    try:
        result = _execute_worker(payload, timeout, env)
    except (subprocess.TimeoutExpired, OSError):
        raise ServiceUnavailable(
            "Report generation could not finish. Please try again later."
        ) from None
    if (
        result.returncode
        or not result.stdout.startswith(b"%PDF-")
        or len(result.stdout) > MAX_PDF
    ):
        raise ServiceUnavailable(
            "Report generation could not finish. Please try again later."
        )
    return result.stdout


def report_scope(actor, result_id):
    with Session(db.engine) as store:
        return (
            store.scalar(
                policies.report_scope(actor, session=store)
                .where(TermResult.id == result_id)
                .with_only_columns(TermResult.id)
                .limit(1)
            )
            is not None
        )


def class_scope(actor, section_id):
    if actor.role != "academic_admin":
        return False
    with Session(db.engine) as store:
        return (
            store.scalar(
                policies.report_scope(actor, session=store)
                .where(TermResult.cohort_section_id == section_id)
                .with_only_columns(TermResult.id)
                .limit(1)
            )
            is not None
        )


def subject_view(subject):
    try:
        exact = subject.assessment_snapshot[0]["subject_average_exact"]
        if not isinstance(exact, str) or len(exact) > 64:
            raise ValueError()
        value = Decimal(exact)
        if (
            not value.is_finite()
            or not 0 <= value <= 100
            or any(
                mark.get("subject_average_exact") != exact
                for mark in subject.assessment_snapshot
            )
        ):
            raise ValueError()
    except (KeyError, IndexError, TypeError, ValueError, InvalidOperation):
        raise Conflict("This report's exact subject snapshot is invalid.") from None
    return SimpleNamespace(
        name_kh=subject.name_kh,
        name_en=subject.name_en,
        coefficient=subject.coefficient,
        average=value,
    )


def _load(store, actor, result_id):
    result = store.scalar(
        policies.report_scope(actor, session=store).where(
            TermResult.id == grading.identifier(result_id)
        )
    )
    if result is None or not policies.can_user_view_student(
        actor,
        result.student_id,
        resource="report",
        publication_id=result.publication_id,
        session=store,
    ):
        raise Forbidden()
    publication = store.get(ResultPublication, result.publication_id)
    if publication.context_snapshot.get("template_version") != "k12-sample-v1" or any(
        publication.context_snapshot.get(k) != v for k, v in report_contract().items()
    ):
        raise Conflict("This report template version is unavailable.")
    subjects = store.scalars(
        select(TermResultSubject)
        .where(TermResultSubject.term_result_id == result.id)
        .order_by(TermResultSubject.id)
    ).all()
    if not 1 <= len(subjects) <= 50:
        raise Conflict("Report exceeds the subject limit.")
    return {
        "result": result,
        "publication": publication,
        "school": publication.context_snapshot,
        "student": result.identity_snapshot,
        "attendance": result.attendance_snapshot["overall"],
        "subjects": [subject_view(s) for s in subjects],
        "issued": publication.published_at.astimezone(
            ZoneInfo("Asia/Phnom_Penh")
        ).strftime("%d %B %Y"),
        "number": display,
    }


def _release(store, actor, data, format_name, count):
    # Called again after rendering: current relationship, publication and session
    # must still permit every included record before the successful audit commits.
    result = data["result"]
    current = _load(store, actor, result.id)
    if current["result"].publication_id != result.publication_id:
        raise Forbidden()
    log_audit(
        actor.id,
        "REPORT_CARD_DOWNLOADED",
        "term_results",
        result.id,
        new_data={
            "publication_id": result.publication_id,
            "student_id": result.student_id,
            "format": format_name,
            "count": count,
            "release_status": "generated_for_release",
        },
        session=store,
        reason="Authorized generated report released; receipt not asserted",
    )


def download(result_id):
    with grading.transaction("academic_admin", "student", "parent") as (store, actor):
        data = _load(store, actor, result_id)
    content = render_pdf(render_template("pdf/report_card_k12.html", **data))
    with grading.transaction("academic_admin", "student", "parent") as (store, actor):
        _release(store, actor, data, "pdf", 1)
    return response(
        content,
        f"report-{data['result'].id}-r{data['publication'].revision}.pdf",
        "application/pdf",
    )


def download_class(section_id):
    with grading.transaction("academic_admin") as (store, actor):
        rows = store.scalars(
            policies.report_scope(actor, session=store)
            .where(TermResult.cohort_section_id == grading.identifier(section_id))
            .order_by(TermResult.id)
            .limit(MAX_BATCH + 1)
        ).all()
        if not rows:
            raise Forbidden()
        if len(rows) > MAX_BATCH:
            raise Conflict(
                "Class ZIP exports support at most 30 reports; use individual downloads for larger classes."
            )
        data = [_load(store, actor, r.id) for r in rows]
        if len({r["result"].publication_id for r in data}) != 1:
            raise Conflict("Class reports must share one publication.")
    stream = BytesIO()
    start = time.monotonic()
    total = 0
    with ZipFile(stream, "w", ZIP_DEFLATED) as archive:
        for item in data:
            remaining = 60 - (time.monotonic() - start)
            if remaining <= 0:
                raise ServiceUnavailable("The class export exceeded its time limit.")
            content = render_pdf(
                render_template("pdf/report_card_k12.html", **item),
                timeout=min(15, remaining),
            )
            total += len(content)
            if total > MAX_ARCHIVE:
                raise Conflict("Class export exceeds 32 MiB.")
            archive.writestr(
                f"report-{item['result'].id}-r{item['publication'].revision}.pdf",
                content,
            )
    content = stream.getvalue()
    if len(content) > MAX_ARCHIVE:
        raise Conflict("Class export exceeds 32 MiB.")
    if time.monotonic() - start > 60:
        raise ServiceUnavailable("The class export exceeded its time limit.")
    with grading.transaction("academic_admin") as (store, actor):
        current_ids = store.scalars(
            policies.report_scope(actor, session=store)
            .where(TermResult.cohort_section_id == section_id)
            .with_only_columns(TermResult.id)
            .order_by(TermResult.id)
        ).all()
        if current_ids != [r["result"].id for r in data]:
            raise Conflict("The class publication changed during rendering.")
        for item in data:
            _release(store, actor, item, "zip", len(data))
    return response(content, f"class-{section_id}-reports.zip", "application/zip")


def response(content, filename, mime):
    return Response(
        content,
        mimetype=mime,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )
