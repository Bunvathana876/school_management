"""Teacher-owned weekly schedules and dated attendance, guarded again in services."""

from datetime import date

from flask import Blueprint, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from werkzeug.exceptions import BadRequest, Conflict

from app.forms.attendance import AttendanceForm, OpenAttendanceForm
from app.forms.grading import GradebookActionForm, GradeEntryForm
from app.security.decorators import object_required, role_required
from app.services import academic_service as academic
from app.services import attendance_service as attendance
from app.services import grading_service as grading

bp = Blueprint("teacher", __name__, url_prefix="/teacher")


@bp.get("/dashboard")
@role_required("teacher")
def dashboard():
    return render_template(
        "teacher/schedule.html", result=attendance.teacher_week(academic.today())
    )


@bp.get("/schedule")
@role_required("teacher")
def schedule():
    try:
        day = (
            date.fromisoformat(request.args["week"])
            if request.args.get("week")
            else academic.today()
        )
    except ValueError:
        raise BadRequest("Choose a valid week date.") from None
    return render_template("teacher/schedule.html", result=attendance.teacher_week(day))


@bp.route("/attendance/<int:slot_id>", methods=["GET", "POST"])
@role_required("teacher")
@object_required(attendance.teacher_slot_scope)
def attendance_sheet(slot_id):
    day = attendance.requested_date()
    context = attendance.teacher_sheet(slot_id, day)
    occurrence = context["data"].occurrence
    initial = {
        "expected_version": occurrence.version if occurrence else None,
        "marks": [
            {
                "enrollment_id": r.enrollment_id,
                "expected_version": r.record.version,
                "status": r.current.status,
                "remark": r.current.remark,
            }
            for r in context["rows"]
            if r.record
        ],
    }
    form, opening = AttendanceForm(data=initial), OpenAttendanceForm()
    error, message, status = None, None, 200
    if request.method == "POST":
        intent = request.form.get("intent")
        try:
            if intent == "open":
                if not opening.validate_on_submit():
                    raise BadRequest(
                        "Confirm that the lesson is held before opening attendance."
                    )
                attendance.open_occurrence(slot_id, day, opening.held_confirmed.data)
            elif intent in {"draft", "submit", "mark_all_present"}:
                if not form.validate_on_submit():
                    status, error = (
                        422,
                        "Review the marked fields and complete valid attendance values.",
                    )
                elif intent == "mark_all_present":
                    if not context["can_edit"]:
                        raise Conflict("This attendance sheet is read-only.")
                    if [m.enrollment_id.data for m in form.marks] != [
                        r.enrollment_id for r in context["rows"]
                    ]:
                        raise Conflict(
                            "The displayed roster changed. Reload before marking it."
                        )
                    for mark in form.marks:
                        mark.status.data = "present"
                    message = "All displayed marks are now Present. Review exceptions, then save or submit. Nothing has been saved yet."
                else:
                    attendance.save_attendance(
                        slot_id,
                        day,
                        form.expected_version.data,
                        [dict(m.data) for m in form.marks],
                        submit=intent == "submit",
                        confirmed=form.reviewed.data,
                    )
            else:
                raise BadRequest("Choose a valid attendance action.")
            if status == 200 and intent != "mark_all_present":
                return redirect(
                    url_for(
                        "teacher.attendance_sheet",
                        slot_id=slot_id,
                        date=day.isoformat(),
                    ),
                    code=303,
                )
        except (BadRequest, Conflict) as exc:
            error, status = exc.description, exc.code
        except (IntegrityError, StaleDataError):
            error, status = (
                "The roster or attendance changed. Reload and review before saving.",
                409,
            )
    if len(form.marks) != len(initial["marks"]):
        # Malformed/missing FieldList entries must never become a template 500.
        form = AttendanceForm(formdata=None, data=initial)
    return render_template(
        "teacher/attendance.html",
        **context,
        form=form,
        opening=opening,
        error=error,
        message=message,
    ), status


@bp.get("/attendance/summary/<int:student_id>/<int:term_id>")
@role_required("teacher")
@object_required(attendance.summary_scope)
def attendance_summary(student_id, term_id):
    return render_template(
        "teacher/summary.html",
        result=attendance.calculate_student_attendance(student_id, term_id),
    )


@bp.get("/gradebooks")
@role_required("teacher")
def gradebooks():
    return render_template("teacher/gradebooks.html", rows=grading.list_gradebooks())


@bp.route("/gradebooks/<int:book_id>", methods=["GET", "POST"])
@role_required("teacher")
@object_required(grading.book_scope)
def gradebook(book_id):
    try:
        assessment_id = (
            int(request.args["assessment"]) if request.args.get("assessment") else None
        )
    except ValueError:
        raise BadRequest("Invalid assessment.") from None
    context = grading.gradebook_detail(book_id, assessment_id)
    initial = {
        "expected_version": context["data"].book.version,
        "marks": [
            {
                "enrollment_id": r.cell.enrollment.id,
                "expected_version": r.original.version if r.original else None,
                "status": r.current.status,
                "score": str(r.current.score) if r.current.score is not None else "",
            }
            for r in context["rows"]
        ],
    }
    form = GradeEntryForm(data=initial)
    action = GradebookActionForm(
        data={"expected_version": context["data"].book.version}
    )
    error, status = None, 200
    if request.method == "POST":
        try:
            intent = request.form.get("intent")
            if intent == "save":
                if not form.validate_on_submit():
                    raise BadRequest("Review the score fields.")
                grading.save_scores(
                    book_id,
                    context["exam"].id,
                    form.expected_version.data,
                    [dict(m.data) for m in form.marks],
                )
            elif intent == "submit":
                if not action.validate_on_submit():
                    raise BadRequest("Review all assessments and confirm submission.")
                grading.submit_gradebook(
                    book_id, action.expected_version.data, action.confirmed.data
                )
            elif intent == "reopen":
                if not action.validate_on_submit():
                    raise BadRequest("Confirm reopening the returned gradebook.")
                grading.reopen_gradebook(book_id, action.expected_version.data)
            else:
                raise BadRequest("Choose a valid gradebook action.")
            return redirect(
                url_for(
                    "teacher.gradebook", book_id=book_id, assessment=context["exam"].id
                ),
                code=303,
            )
        except (BadRequest, Conflict) as exc:
            error, status = exc.description, exc.code
        except (IntegrityError, StaleDataError):
            error, status = "Scores or review state changed. Reload before saving.", 409
    if len(form.marks) != len(initial["marks"]):
        form = GradeEntryForm(formdata=None, data=initial)
    return render_template(
        "teacher/gradebook.html", **context, form=form, action=action, error=error
    ), status
