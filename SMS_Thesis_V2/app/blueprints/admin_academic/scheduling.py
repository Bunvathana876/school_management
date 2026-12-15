"""Teaching assignments, timetables, and attendance oversight routes."""

from datetime import date, timedelta

from flask import Response, jsonify, redirect, render_template, request, url_for
from werkzeug.exceptions import BadRequest

from app.blueprints.admin_academic.common import ERRORS, bp, failure, fill_choices, page_number
from app.forms.attendance import (
    AttendanceCorrectionForm,
    ConfirmAttendanceCorrectionForm,
)
from app.forms.schedule import AssignmentForm, EndSlotForm, SlotForm
from app.security.decorators import object_required, role_required, step_up_required
from app.services import academic_service as service
from app.services import attendance_service as attendance
from app.services import schedule_service as schedule


@bp.get("/assignments")
@role_required("academic_admin")
def assignments():
    page = page_number()
    rows, total = schedule.list_assignments(page)
    return render_template(
        "admin_academic/assignments.html",
        rows=rows,
        total=total,
        page=page,
        pages=(total + 24) // 25,
    )


@bp.route("/assignments/new", methods=["GET", "POST"])
@role_required("academic_admin")
def assignment_new():
    choices, _ = schedule.editor_context()
    form = AssignmentForm()
    fill_choices(form, choices)
    error, status = None, 200
    if form.validate_on_submit():
        try:
            first, end = service.interval(form.first.data, form.last.data)
            schedule.create_assignment(
                form.class_section_id.data,
                form.subject_id.data,
                form.teacher_id.data,
                first,
                end,
                form.confirmed.data,
            )
            return redirect(url_for("admin_academic.assignments"), code=303)
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title="Assign a teacher to a class subject",
        resource=None,
        row=None,
        error=error,
    ), status


@bp.route("/timetable/new", methods=["GET", "POST"])
@bp.route("/timetable/<int:slot_id>/edit", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(schedule.editor_scope)
def timetable_editor(slot_id=None):
    choices, old = schedule.editor_context(slot_id)
    values = {}
    if old:
        values = {
            "assignment_id": old.teaching_assignment_id,
            "classroom_id": old.classroom_id,
            "weekday": old.weekday,
            "start_time": old.start_time,
            "end_time": old.end_time,
            "first": max(old.start_date, service.today() + timedelta(days=1)),
            "last": old.end_exclusive - timedelta(days=1),
            "expected_version": old.version,
        }
    form = SlotForm(data=values)
    fill_choices(form, choices)
    error, message, status = None, None, 200
    checking = request.form.get("intent") == "check" or "check" in request.form
    live = checking and request.accept_mimetypes.best == "application/json"
    if form.validate_on_submit():
        try:
            first, end = service.interval(form.first.data, form.last.data)
            data = {
                k: form[k].data
                for k in (
                    "assignment_id",
                    "classroom_id",
                    "weekday",
                    "start_time",
                    "end_time",
                    "expected_version",
                )
            }
            data.update(first=first, end=end)
            if checking:
                conflicts = schedule.check_slot(data, slot_id)
                if conflicts:
                    error, status = "\n".join(conflicts), 409
                else:
                    message = "No conflicts found. Saving checks the schedule again."
            else:
                _, section_id = schedule.save_slot(data, slot_id)
                occurrence = first + timedelta(
                    days=(data["weekday"] - first.weekday()) % 7
                )
                return redirect(
                    url_for(
                        "admin_academic.timetable",
                        scope="class",
                        ref_id=section_id,
                        week=occurrence.isoformat(),
                    ),
                    code=303,
                )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    if live:
        errors = [error] if error else [str(e) for field in form for e in field.errors]
        return jsonify(valid=status == 200, message=message, errors=errors), status
    return render_template(
        "admin_academic/timetable_editor.html",
        form=form,
        old=old,
        error=error,
        message=message,
    ), status


@bp.route("/timetable/<int:slot_id>/end", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(schedule.slot_scope)
def timetable_end(slot_id):
    _, old = schedule.editor_context(slot_id)
    form = EndSlotForm(
        data={
            "expected_version": old.version,
            "effective_date": max(old.start_date, service.today() + timedelta(days=1)),
        }
    )
    error, status = None, 200
    if form.validate_on_submit():
        try:
            section_id = schedule.end_slot(
                slot_id,
                form.expected_version.data,
                form.effective_date.data,
                form.confirmed.data,
            )
            return redirect(
                url_for(
                    "admin_academic.timetable",
                    scope="class",
                    ref_id=section_id,
                    week=form.effective_date.data.isoformat(),
                ),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/timetable_end.html", old=old, form=form, error=error
    ), status


def timetable_query():
    scope = request.args.get("scope", "class")
    if scope not in {"class", "teacher"}:
        raise BadRequest("Choose a class or teacher view.")
    raw = request.args.get("ref_id") or request.args.get(
        "class_section_id" if scope == "class" else "teacher_id", "0"
    )
    try:
        ref_id = int(raw)
        if not 0 <= ref_id < 2**63:
            raise ValueError()
        selected = (
            date.fromisoformat(request.args["week"])
            if request.args.get("week")
            else service.today()
        )
        return scope, ref_id, schedule.week_start(selected)
    except (ValueError, TypeError):
        raise BadRequest("Choose a valid timetable scope and week date.") from None


@bp.get("/timetable")
@role_required("academic_admin")
def timetable():
    scope, ref_id, week = timetable_query()
    choices, _ = schedule.editor_context()
    result = schedule.weekly(scope, ref_id, week) if ref_id else None
    return render_template(
        "admin_academic/timetable.html",
        choices=choices,
        scope=scope,
        ref_id=ref_id,
        week=week,
        result=result,
    )


@bp.get("/timetable/print")
@role_required("academic_admin")
def timetable_print():
    scope, ref_id, week = timetable_query()
    result = schedule.weekly(scope, ref_id, week, output="print")
    return render_template("admin_academic/timetable_print.html", result=result)


@bp.get("/timetable/export.csv")
@role_required("academic_admin")
def timetable_export():
    scope, ref_id, week = timetable_query()
    content = schedule.weekly(scope, ref_id, week, output="csv")
    return Response(
        content,
        mimetype="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="sms-{scope}-timetable-{week.isoformat()}.csv"'
        },
    )


@bp.get("/attendance")
@role_required("academic_admin")
def attendance_directory():
    page = page_number()
    rows, total = attendance.list_sessions(page)
    return render_template(
        "admin_academic/attendance.html", rows=rows, page=page, pages=(total + 24) // 25
    )


@bp.get("/attendance/<int:session_id>")
@role_required("academic_admin")
@object_required(attendance.admin_session_scope)
def attendance_detail(session_id):
    return render_template(
        "admin_academic/attendance_detail.html", **attendance.admin_sheet(session_id)
    )


@bp.route("/attendance/records/<int:record_id>/correction", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(attendance.admin_record_scope)
def attendance_correction(record_id):
    data = attendance.correction_editor(record_id)
    form = AttendanceCorrectionForm(
        data={
            "record_version": data.record.version,
            "session_version": data.occurrence.version,
            "previous_correction_id": data.current.correction_id or 0,
            "status": data.current.status,
            "remark": data.current.remark,
        }
    )
    error, status = None, 200
    if form.validate_on_submit():
        try:
            correction_id = attendance.prepare_correction(record_id, form.data)
            return redirect(
                url_for(
                    "admin_academic.confirm_attendance_correction",
                    correction_id=correction_id,
                ),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/attendance_correction.html", data=data, form=form, error=error
    ), status


@bp.route(
    "/attendance/corrections/<int:correction_id>/confirm", methods=["GET", "POST"]
)
@role_required("academic_admin")
@object_required(attendance.correction_scope)
@step_up_required(action=attendance.CORRECTION_ACTION, confirmation_post=True)
def confirm_attendance_correction(correction_id):
    proposal = attendance.correction_review(correction_id)
    form = ConfirmAttendanceCorrectionForm()
    error, status = None, 200
    if form.validate_on_submit():
        try:
            session_id = attendance.apply_correction(correction_id, form.confirmed.data)
            return redirect(
                url_for("admin_academic.attendance_detail", session_id=session_id),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/attendance_confirm.html",
        proposal=proposal,
        form=form,
        error=error,
    ), status


@bp.get("/attendance/students/<int:student_id>/<int:term_id>")
@role_required("academic_admin")
@object_required(attendance.summary_scope)
def attendance_summary(student_id, term_id):
    return render_template(
        "admin_academic/attendance_summary.html",
        result=attendance.calculate_student_attendance(student_id, term_id),
        student_id=student_id,
        term_id=term_id,
    )


@bp.get("/attendance/students/<int:student_id>/<int:term_id>/export.csv")
@role_required("academic_admin")
@object_required(attendance.summary_scope)
def attendance_summary_export(student_id, term_id):
    result = attendance.calculate_student_attendance(student_id, term_id)
    content = attendance.export_student_attendance_csv(result)
    return Response(
        content,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="sms-attendance-{result["student_code"]}-term-{term_id}.csv"'
            ),
            "Cache-Control": "private, no-store",
        },
    )
