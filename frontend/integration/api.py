"""JSON read API for the Next.js frontend. No academic logic lives here.

Every endpoint is declared with the original `role_required` decorator, so the
backend's own five-gate session guard runs first: live server session, phase,
role, object policy and activity. Record-level data is produced only by the
original services, which re-authorize inside their own locked transactions and
write their own audit records.

Exception: the three dashboard `metrics` endpoints reuse the existing
`ui_context` helpers, which read aggregate counts through a plain session. They
are still role-gated by the guard, return only counts (plus the teacher's own
profile, filtered by the signed-in user id), and write no READ audit row.

Deliberate constraints:
  * Read-only. Mutations, logins, MFA and every sensitive confirmation stay on
    the original CSRF-protected Flask forms, which bind step-up proof to their
    own route names.
  * No secrets, password hashes, MFA secrets or session tokens are serialized.
  * Responses inherit the backend's `no-store` headers, so no authenticated
    academic data is cached between accounts.
"""

from __future__ import annotations

from datetime import date

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import BadRequest

from app.security.decorators import ROLES, object_required, role_required
from app.services import academic_service as academic
from app.services import attendance_service as attendance
from app.services import grading_service as grading
from app.services import publication_service as publication
from app.services import schedule_service as schedule
from app.services.audit_service import list_audit_logs

bp = Blueprint("api", __name__, url_prefix="/api")
PAGE_SIZE = 25


def page_arg() -> int:
    raw = request.args.get("page", "1")
    # isdigit() alone accepts non-ASCII digits that int() then rejects, which
    # would surface as a 500. Match portal.requested_child's stricter check.
    if not (raw.isascii() and raw.isdigit()) or not 1 <= int(raw) <= 100000:
        raise BadRequest("Invalid page.")
    return int(raw)


def text_arg(name: str, maximum: int = 100) -> str:
    value = request.args.get(name, "").strip()
    if len(value) > maximum:
        raise BadRequest(f"{name} is too long.")
    return value


def iso(value):
    return value.isoformat() if isinstance(value, date) else value


def pages(total: int) -> int:
    return (total + PAGE_SIZE - 1) // PAGE_SIZE


def number(value):
    """Exact decimals cross JSON as strings; floats would lose precision."""
    return None if value is None else str(value)


@bp.get("/csrf")
@role_required(*ROLES)
def csrf_token():
    """Same-origin token for Flask forms posted from Next.js pages (sign-out).

    Fetched by the browser itself so Flask's Set-Cookie lands in the browser and
    the token matches that browser's session. Other origins cannot read it
    (no CORS headers, SameSite=Strict cookie).
    """
    from flask_wtf.csrf import generate_csrf

    return jsonify(csrf_token=generate_csrf())


@bp.get("/session")
@role_required(*ROLES)
def session_info():
    from flask import g

    from ui_context import ROLE_LABELS

    user = g.sms_identity.user
    role_en, role_kh = ROLE_LABELS.get(user.role, (user.role, ""))
    return jsonify(
        user={
            "user_code": user.user_code,
            "role": user.role,
            "role_label_en": role_en,
            "role_label_kh": role_kh,
            "mfa_enabled": bool(user.mfa_enabled),
        },
    )


# ---------------------------------------------------------------- super admin


@bp.get("/admin/super/metrics")
@role_required("super_admin")
def super_metrics():
    from ui_context import _super_admin_metrics

    return jsonify(_super_admin_metrics())


@bp.get("/admin/super/users")
@role_required("super_admin")
def super_users():
    from app.services import identity_service as identity

    role = text_arg("role", 40)
    state = text_arg("is_active", 10)
    if role not in ROLES | {""} or state not in {"", "true", "false"}:
        raise BadRequest("Invalid filter.")
    page = page_arg()
    rows, total = identity.list_accounts(
        q=text_arg("q"), role=role, is_active=state, page=page
    )
    return jsonify(
        rows=[
            {
                "id": row.id,
                "user_code": row.user_code,
                "role": row.role,
                "is_active": bool(row.is_active),
                "mfa_enabled": bool(row.mfa_enabled),
                "must_change_password": bool(row.must_change_password),
                "full_name_kh": row.full_name_kh,
                "full_name_en": row.full_name_en,
            }
            for row in rows
        ],
        total=total,
        page=page,
        pages=pages(total),
    )


@bp.get("/admin/super/audit-logs")
@role_required("super_admin")
def super_audit_logs():
    def day(name):
        raw = request.args.get(name, "").strip()
        if not raw:
            return None
        try:
            return date.fromisoformat(raw)
        except ValueError:
            raise BadRequest(f"Invalid {name}.") from None

    page = page_arg()
    rows, total = list_audit_logs(
        actor_code=text_arg("actor", 40),
        action=text_arg("action", 64),
        target_table=text_arg("target_table", 64),
        date_from=day("date_from"),
        date_to=day("date_to"),
        page=page,
    )
    return jsonify(
        # The service already redacts payloads; only reviewed fields are sent.
        rows=[
            {
                "id": row["id"],
                "created_at": row["created_at"].isoformat(),
                "actor_code": row["actor_code"],
                "action": row["action"],
                "target_table": row["target_type"],
                "target_id": row["target_id"],
                "reason": row["reason"],
            }
            for row in rows
        ],
        total=total,
        page=page,
        pages=pages(total),
    )


# ------------------------------------------------------------- academic admin


@bp.get("/admin/academic/metrics")
@role_required("academic_admin")
def academic_metrics():
    from ui_context import _academic_admin_metrics

    return jsonify(_academic_admin_metrics())


@bp.get("/admin/academic/resources/<resource>")
@role_required("academic_admin")
@object_required(academic.resource_scope)
def academic_resource(resource):
    if resource not in academic.RESOURCES:
        raise BadRequest("Unknown resource.")
    model, title, fields, _ = academic.RESOURCES[resource]
    page = page_arg()
    rows, total = academic.list_resource(resource, page=page, q=text_arg("q"))
    labels = resource_labels(resource, rows)
    return jsonify(
        resource=resource,
        title=title,
        fields=list(fields),
        rows=[
            {
                "id": row.id,
                **{key: iso(getattr(row, key)) for key in fields},
                **{
                    key: values.get(getattr(row, key.removesuffix("_label") + "_id"))
                    for key, values in labels.items()
                },
            }
            for row in rows
        ],
        total=total,
        page=page,
        pages=pages(total),
    )


def resource_labels(resource, rows):
    """Resolve only the references on this page for academic-admin display."""
    if not rows or resource not in {"terms", "curricula", "classes"}:
        return {}

    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.extensions import db
    from app.models import AcademicYear, Classroom, Curriculum, GradeLevel, TeacherProfile, Term

    def ids(field):
        return {getattr(row, field) for row in rows if getattr(row, field) is not None}

    with Session(db.engine) as store:
        if resource == "terms":
            return {
                "academic_year_label": dict(
                    store.execute(
                        select(AcademicYear.id, AcademicYear.name).where(
                            AcademicYear.id.in_(ids("academic_year_id"))
                        )
                    ).all()
                )
            }
        if resource == "curricula":
            return {
                "grade_level_label": dict(
                    store.execute(
                        select(GradeLevel.id, GradeLevel.name_en).where(
                            GradeLevel.id.in_(ids("grade_level_id"))
                        )
                    ).all()
                )
            }

        curriculum_rows = store.execute(
            select(Curriculum.id, GradeLevel.code, Curriculum.stream, Curriculum.curriculum_version)
            .join(GradeLevel, GradeLevel.id == Curriculum.grade_level_id)
            .where(Curriculum.id.in_(ids("curriculum_id")))
        ).all()
        return {
            "term_label": dict(
                store.execute(select(Term.id, Term.name).where(Term.id.in_(ids("term_id")))).all()
            ),
            "curriculum_label": {
                id: f"{grade} · {stream.replace('_', ' ')} · v{version}"
                for id, grade, stream, version in curriculum_rows
            },
            "homeroom_teacher_label": dict(
                store.execute(
                    select(TeacherProfile.id, TeacherProfile.full_name_kh).where(
                        TeacherProfile.id.in_(ids("homeroom_teacher_id"))
                    )
                ).all()
            ),
            "default_room_label": dict(
                store.execute(
                    select(Classroom.id, Classroom.room_code).where(
                        Classroom.id.in_(ids("default_room_id"))
                    )
                ).all()
            ),
        }


@bp.get("/admin/academic/parent-links")
@role_required("academic_admin")
def academic_parent_links():
    page = page_arg()
    rows, total = academic.list_links(page)
    return jsonify(
        rows=[
            {
                "id": link.id,
                "status": link.status,
                "relationship_kh": link.relationship_kh,
                "relationship_en": link.relationship_en,
                "guardian_code": guardian_code,
                "student_code": student_code,
            }
            for link, guardian_code, student_code in rows
        ],
        total=total,
        page=page,
        pages=pages(total),
    )


@bp.get("/admin/academic/attendance")
@role_required("academic_admin")
def academic_attendance():
    page = page_arg()
    rows, total = attendance.list_sessions(page)
    return jsonify(
        rows=[
            {
                "id": occurrence.id,
                "local_date": iso(occurrence.local_date),
                "status": occurrence.status,
                "section_code": section.code,
                "detail_href": f"/admin/academic/attendance/{occurrence.id}",
            }
            for occurrence, section in rows
        ],
        total=total,
        page=page,
        pages=pages(total),
    )


@bp.get("/admin/academic/gradebooks")
@role_required("academic_admin")
def academic_gradebooks():
    return jsonify(rows=gradebook_rows())


@bp.get("/admin/academic/publications")
@role_required("academic_admin")
def academic_publications():
    return jsonify(
        rows=[
            {
                "id": term.id,
                "code": term.code,
                "name": term.name,
                "status": term.status,
                "start_date": iso(term.start_date),
                "end_exclusive": iso(term.end_exclusive),
                "published": term.current_publication_id is not None,
            }
            for term in publication.directory()
        ]
    )


@bp.get("/admin/academic/reports")
@role_required("academic_admin")
def academic_reports():
    return jsonify(rows=report_rows())


# -------------------------------------------------------------------- teacher


def gradebook_rows():
    """Shared projection; the service scopes rows to the caller's own role."""
    return [
        {
            "id": book.id,
            "status": book.status,
            "section_code": section.code,
            "subject_code": subject.code,
            "subject_name_kh": subject.name_kh,
            "subject_name_en": subject.name_en,
        }
        for book, _assignment, section, subject in grading.list_gradebooks()
    ]


def report_rows():
    """Published report rows plus a download link valid for the caller's role.

    A parent's download route re-selects the child server-side, defaulting to
    the first linked child, so each link must name its own student (the original
    Jinja template does the same). The server still re-checks guardian
    authority, so the parameter is a selector, never a grant.
    """
    from flask import g

    role = g.sms_identity.user.role
    prefix = (
        "/admin/academic/reports" if role == "academic_admin" else "/portal/reports"
    )
    return [
        {
            "id": result.id,
            "student_id": result.student_id,
            "student_code": result.identity_snapshot["student_code"],
            "student_name_kh": result.identity_snapshot["name_kh"],
            "section_code": result.identity_snapshot.get("section_code"),
            "average": number(result.average),
            "letter_grade": result.letter_grade,
            "passed": bool(result.passed),
            "rank": result.rank,
            "cohort_size": result.cohort_size,
            "term": snapshot.get("term"),
            "pdf_href": f"{prefix}/{result.id}.pdf"
            + (f"?student_id={result.student_id}" if role == "parent" else ""),
        }
        for result, snapshot in report_rows_raw()
    ]


def report_rows_raw():
    for row in publication.report_directory():
        yield row[0], row[-1]


@bp.get("/teacher/metrics")
@role_required("teacher")
def teacher_metrics():
    from flask import g

    from ui_context import _teacher_metrics

    return jsonify(_teacher_metrics(g.sms_identity.user.id))


@bp.get("/teacher/week")
@role_required("teacher")
def teacher_week():
    raw = request.args.get("week", "")
    try:
        day = date.fromisoformat(raw) if raw else academic.today()
    except ValueError:
        raise BadRequest("Invalid week.") from None
    result = attendance.teacher_week(day)
    return jsonify(
        week=iso(result["week"]),
        today=iso(result["today"]),
        days=[
            {
                "name": entry["name"],
                "date": iso(entry["date"]),
                "lessons": [
                    {
                        "slot_id": lesson.slot.id,
                        "start_time": lesson.slot.start_time.strftime("%H:%M"),
                        "end_time": lesson.slot.end_time.strftime("%H:%M"),
                        "section_code": lesson.section.code,
                        "subject_name_kh": lesson.subject.name_kh,
                        "subject_name_en": lesson.subject.name_en,
                        "room": lesson.room.room_code if lesson.room else None,
                        "status": lesson.status,
                        "available": bool(lesson.available),
                        "today": bool(lesson.today),
                        # Marking stays on the original CSRF-protected sheet.
                        "sheet_href": f"/teacher/attendance/{lesson.slot.id}"
                        f"?date={iso(lesson.date)}",
                    }
                    for lesson in entry["lessons"]
                ],
            }
            for entry in result["days"]
        ],
    )


@bp.get("/teacher/gradebooks")
@role_required("teacher")
def teacher_gradebooks():
    return jsonify(rows=gradebook_rows())


# ------------------------------------------------------------ student /parent


@bp.get("/portal/overview")
@role_required("student", "parent")
def portal_overview():
    """Reuses the original portal helpers, including their child-scope checks."""
    from app.blueprints import portal
    from app.services.audit_service import log_audit
    from app.services.grading_service import transaction

    with transaction("student", "parent") as (store, actor):
        children, student = portal.selected_student(store, actor, "overview")
        if student is None:
            return jsonify(children=[], student=None)
        key = student["id"]
        today = academic.today()
        context = portal.attendance_context(store, actor, key, today, "overview")
        lessons = portal.weekly_schedule(store, key, today)
        log_audit(
            actor.id,
            "READ",
            "student_profiles",
            key,
            session=store,
            reason="Scoped family portal overview (JSON)",
        )
        placement = context["placement"]
        summary = context["summary"]
        overall = summary["overall"] if summary else None
        return jsonify(
            children=[
                {
                    "id": child["id"],
                    "student_code": child["student_code"],
                    "full_name_kh": child["full_name_kh"],
                    "full_name_en": child.get("full_name_en"),
                }
                for child in children
            ],
            student={
                "id": key,
                "student_code": student["student_code"],
                "full_name_kh": student["full_name_kh"],
                "full_name_en": student.get("full_name_en"),
            },
            placement=(
                {
                    "section_code": placement.ClassSection.code,
                    "section_name_kh": placement.ClassSection.name_kh,
                    "term": placement.Term.name,
                    "homeroom_kh": placement.TeacherProfile.full_name_kh
                    if placement.TeacherProfile
                    else None,
                }
                if placement
                else None
            ),
            attendance=(
                {
                    key_: number(overall.get(key_))
                    for key_ in ("present", "late", "absent", "excused", "rate")
                }
                if overall
                else None
            ),
            lessons=[
                {
                    "date": iso(day),
                    "weekday": slot.weekday,
                    "start_time": slot.start_time.strftime("%H:%M"),
                    "end_time": slot.end_time.strftime("%H:%M"),
                    "subject_name_kh": subject.name_kh,
                    "subject_name_en": subject.name_en,
                    "teacher_name_kh": teacher.full_name_kh if teacher else None,
                    "room": room.room_code if room else None,
                }
                for day, slot, subject, teacher, room in lessons
            ],
        )


@bp.get("/portal/reports")
@role_required("student", "parent")
def portal_reports():
    return jsonify(rows=report_rows())


def register_api(app) -> None:
    app.register_blueprint(bp)
