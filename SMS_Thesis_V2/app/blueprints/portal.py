"""Student and verified-guardian portal."""

from datetime import timedelta
from decimal import Decimal

from flask import Blueprint, abort, render_template, request
from flask_login import current_user
from sqlalchemy import select

from app.models import (
    ClassSection,
    Enrollment,
    GradingPolicy,
    ResultPublication,
    StudentProfile,
    TeacherProfile,
    Term,
    TermResult,
    TermResultSubject,
    TimetableSlot,
)
from app.security import policies
from app.security.decorators import object_required, role_required
from app.security.sessions import SessionRejected
from app.services import academic_service as academic
from app.services import attendance_service as attendance
from app.services import pdf_service as pdf
from app.services import schedule_service as schedule
from app.services.audit_service import log_audit
from app.services.grading_service import transaction
from app.services.rules import round_average

bp = Blueprint("portal", __name__)


def requested_child():
    values = request.args.getlist("student_id")
    if current_user.role == "student" or not values:
        return None
    if (
        len(values) != 1
        or not values[0].isascii()
        or not values[0].isdigit()
        or len(values[0]) > 19
    ):
        raise SessionRejected("object")
    key = int(values[0])
    if not 0 < key < 2**63:
        raise SessionRejected("object")
    return key


def weekly_schedule(store, student_id, today):
    monday = today - timedelta(days=today.weekday())
    query = (
        schedule._joined()
        .join(Enrollment, Enrollment.class_section_id == ClassSection.id)
        .add_columns(Enrollment)
        .where(
            Enrollment.student_id == student_id,
            Enrollment.start_date < monday + timedelta(days=7),
            Enrollment.end_exclusive > monday,
            TimetableSlot.status == "active",
            TimetableSlot.start_date < monday + timedelta(days=7),
            TimetableSlot.end_exclusive > monday,
            ClassSection.status == "active",
        )
        .order_by(TimetableSlot.weekday, TimetableSlot.start_time)
    )
    lessons = []
    for (
        slot,
        assignment,
        section,
        subject,
        teacher,
        room,
        term,
        enrollment,
    ) in store.execute(query):
        day = monday + timedelta(days=slot.weekday)
        if all(
            item.start_date <= day < item.end_exclusive
            for item in (slot, assignment, term, enrollment)
        ):
            lessons.append((day, slot, subject, teacher, room))
    return lessons


def latest_exam(store, actor, student_id):
    """Points earned out of possible points on the latest published exam date."""
    results = (
        policies.report_scope(actor, session=store)
        .where(TermResult.student_id == student_id)
        .with_only_columns(TermResult.id)
    )
    snapshots = store.scalars(
        select(TermResultSubject.assessment_snapshot).where(
            TermResultSubject.term_result_id.in_(results)
        )
    )
    latest = None
    earned = possible = Decimal(0)
    for snapshot in snapshots:
        for mark in snapshot:
            if mark["kind"] not in {"monthly_exam", "semester_exam"}:
                continue
            day = mark["date"]
            if latest is None or day > latest:
                latest = day
                earned = possible = Decimal(0)
            if day == latest:
                earned += Decimal(mark["score"])
                possible += Decimal(mark["max_score"])
    return (latest, round_average(100 * earned / possible)) if possible else None


def selected_student(store, actor, view):
    children = (
        store.execute(
            policies.student_scope(current_user, session=store).order_by(
                StudentProfile.id
            )
        )
        .mappings()
        .all()
    )
    archived_reports = {}
    if view == "reports":
        # An archived profile may retain access to its immutable published history.
        live_ids = {row.id for row in children}
        history = store.scalars(
            policies.report_scope(actor, session=store)
            .where(TermResult.student_id.not_in(live_ids))
            .order_by(TermResult.id.desc())
        )
        for result in history:
            if result.student_id in archived_reports:
                continue
            archived_reports[result.student_id] = result.publication_id
            snapshot = result.identity_snapshot
            children.append(
                {
                    "id": result.student_id,
                    "full_name_kh": snapshot["name_kh"],
                    "full_name_en": snapshot.get("name_en"),
                    "student_code": snapshot["student_code"],
                }
            )
        children = sorted((dict(row) for row in children), key=lambda row: row["id"])
    key = requested_child()
    if key is None and children:
        key = children[0]["id"]
    access = (
        {"resource": "report", "publication_id": archived_reports[key]}
        if key in archived_reports
        else {}
    )
    if not policies.can_user_view_student(current_user, key, session=store, **access):
        if key is None:
            return children, None
        raise SessionRejected("object")
    student = next((row for row in children if row["id"] == key), None)
    if student is None:
        raise SessionRejected("object")
    return children, student


def attendance_context(store, actor, key, today, view):
    data = {}
    placement = store.execute(
        select(ClassSection, TeacherProfile, Term)
        .join(Enrollment, Enrollment.class_section_id == ClassSection.id)
        .join(Term, Term.id == ClassSection.term_id)
        .outerjoin(
            TeacherProfile,
            TeacherProfile.id == ClassSection.homeroom_teacher_id,
        )
        .where(
            Enrollment.student_id == key,
            Enrollment.start_date <= today,
            Enrollment.end_exclusive > today,
            ClassSection.status == "active",
            Term.start_date <= today,
            Term.end_exclusive > today,
        )
    ).first()
    data.update(placement=placement, summary=None, history=[])
    status = request.args.get("status", "")
    if view == "attendance" and status not in {"", "absent", "late", "excused"}:
        abort(400)
    data["status"] = status
    term = placement.Term if placement else None
    if view == "attendance":
        terms = store.scalars(
            select(Term)
            .join(ClassSection, ClassSection.term_id == Term.id)
            .join(Enrollment, Enrollment.class_section_id == ClassSection.id)
            .where(Enrollment.student_id == key, Enrollment.start_date <= today)
            .distinct()
            .order_by(Term.start_date.desc(), Term.id.desc())
        ).all()
        term = term or next(iter(terms), None)
        if "term_id" in request.args:
            term = next(
                (item for item in terms if str(item.id) == request.args["term_id"]),
                None,
            )
            if term is None:
                raise SessionRejected("object")
        data.update(terms=terms, selected_term=term)
    policy = (
        store.get(GradingPolicy, term.grading_policy_id)
        if term and term.grading_policy_id
        else None
    )
    if policy and policy.status == "frozen":
        history = []
        data["summary"] = attendance._calculate_student_attendance(
            store,
            actor,
            key,
            term.id,
            history=history if view == "attendance" else None,
        )
        data["history"] = sorted(
            (entry for entry in history if not status or entry[2] == status),
            reverse=True,
        )
    return data


def published_context(store, actor, key, view):
    data = {}
    query = (
        policies.report_scope(actor, session=store)
        .where(TermResult.student_id == key)
        .join(ResultPublication, ResultPublication.id == TermResult.publication_id)
        .add_columns(ResultPublication.context_snapshot)
        .order_by(ResultPublication.published_at.desc(), TermResult.id.desc())
    )
    rows = store.execute(query.limit(1) if view == "overview" else query).all()
    data["rows"] = rows
    if view == "reports":
        details = {}
        for subject in store.scalars(
            select(TermResultSubject)
            .where(TermResultSubject.term_result_id.in_([row.id for row, _ in rows]))
            .order_by(TermResultSubject.id)
        ):
            details.setdefault(subject.term_result_id, []).append(
                (pdf.subject_view(subject), subject.assessment_snapshot)
            )
        data["details"] = details
    return data


def family_page(view):
    with transaction("student", "parent") as (store, actor):
        children, student = selected_student(store, actor, view)
        if student is None:
            return render_template("portal/empty.html")
        key = student["id"]
        today = academic.today()
        data = {"view": view, "children": children, "student": student}
        if view in {"overview", "attendance"}:
            data.update(attendance_context(store, actor, key, today, view))
        if view == "overview":
            data["exam"] = latest_exam(store, actor, key)
        if view == "schedule":
            data["lessons"] = weekly_schedule(store, key, today)
        if view in {"reports", "overview"}:
            data.update(published_context(store, actor, key, view))
        log_audit(
            actor.id,
            "READ",
            "student_profiles",
            key,
            session=store,
            reason="Scoped family portal " + view,
        )
        return render_template("portal/page.html", **data)


@bp.get("/student/dashboard")
@role_required("student")
def student_dashboard():
    return family_page("overview")


@bp.get("/parent/dashboard")
@role_required("parent")
def parent_dashboard():
    return family_page("overview")


@bp.get("/portal/overview")
@role_required("student", "parent")
def overview():
    return family_page("overview")


@bp.get("/portal/schedule")
@role_required("student", "parent")
def schedule_page():
    return family_page("schedule")


@bp.get("/portal/attendance")
@role_required("student", "parent")
def attendance_page():
    return family_page("attendance")


@bp.get("/portal/reports")
@role_required("student", "parent")
def reports():
    return family_page("reports")


@bp.get("/portal/reports/<int:result_id>.pdf")
@role_required("student", "parent")
@object_required(pdf.report_scope)
def download_report(result_id):
    with transaction("student", "parent") as (store, actor):
        result = store.scalar(
            policies.report_scope(actor, session=store).where(
                TermResult.id == result_id
            )
        )
        if result is None:
            raise SessionRejected("object")
        if actor.role == "parent":
            _, child = selected_student(store, actor, "reports")
            if child is None or child["id"] != result.student_id:
                raise SessionRejected("object")
        if not policies.can_user_view_student(
            current_user,
            result.student_id,
            resource="report",
            publication_id=result.publication_id,
            session=store,
        ):
            raise SessionRejected("object")
    return pdf.download(result_id)
