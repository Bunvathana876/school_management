"""Academic-admin setup, dated enrollment and verified guardian authority."""

from datetime import date, timedelta
from zoneinfo import ZoneInfo

from flask import (
    Blueprint,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from werkzeug.exceptions import BadRequest, HTTPException
from wtforms.fields.choices import SelectChoice

from app.forms.academic import (
    FORMS,
    ConfirmationForm,
    EnrollmentForm,
    LinkForm,
    OfferingForm,
    ProfileForm,
    TransferForm,
)
from app.forms.attendance import (
    AttendanceCorrectionForm,
    ConfirmAttendanceCorrectionForm,
)
from app.forms.grading import (
    AssessmentForm,
    ConfirmGradingForm,
    CreateGradebookForm,
    GradeCorrectionForm,
    PolicyForm,
    PolicySubjectForm,
    ReviewGradebookForm,
)
from app.forms.imports import ImportCommitForm, ImportedLinkReviewForm, ImportForm
from app.forms.publication import PublicationForm
from app.forms.schedule import AssignmentForm, EndSlotForm, SlotForm
from app.models import Assessment
from app.security.decorators import object_required, role_required, step_up_required
from app.services import academic_service as service
from app.services import attendance_service as attendance
from app.services import enrollment_service as enrollment
from app.services import grading_service as grading
from app.services import import_service as imports
from app.services import pdf_service as pdf
from app.services import publication_service as publication
from app.services import schedule_service as schedule

bp = Blueprint("admin_academic", __name__, url_prefix="/admin/academic")


@bp.app_template_filter("report_decimal")
def report_decimal(value):
    return pdf.display(value)


@bp.app_template_filter("last_included_date")
def last_included_date(end_exclusive):
    return end_exclusive - timedelta(days=1)


@bp.app_template_filter("import_last_date")
def import_last_date(value):
    return date.fromisoformat(value) - timedelta(days=1)


@bp.app_template_filter("import_local_time")
def import_local_time(value):
    return (
        value.astimezone(ZoneInfo("Asia/Phnom_Penh")).strftime("%Y-%m-%d %H:%M")
        + " (Phnom Penh)"
    )


def page_number():
    try:
        page = int(request.args.get("page", "1"))
        if not 1 <= page <= 100000:
            raise ValueError()
        return page
    except ValueError:
        raise BadRequest("Invalid page number.") from None


def fill_choices(form, data=None):
    data = service.choice_data() if data is None else data
    for key, values in data.items():
        if key in form:
            form[key].choices = [SelectChoice(v, label) for v, label in values]


def failure(exc):
    if isinstance(exc, HTTPException):
        if exc.code not in {400, 404, 409, 422}:
            raise exc
        return exc.description, exc.code
    return (
        "The change conflicts with existing data or historical records. Review the current details and try again.",
        409,
    )


ERRORS = (HTTPException, IntegrityError, DataError, StaleDataError)


@bp.get("/dashboard")
@role_required("academic_admin")
def dashboard():
    return render_template("admin_academic/dashboard.html", resources=service.RESOURCES)


@bp.get("/<resource>")
@role_required("academic_admin")
@object_required(service.resource_scope)
def directory(resource):
    spec = service.resource(resource)
    page = page_number()
    q = request.args.get("q", "").strip()
    rows, total = service.list_resource(resource, page=page, q=q)
    return render_template(
        "admin_academic/directory.html",
        resource=resource,
        title=spec[1],
        rows=rows,
        total=total,
        page=page,
        pages=(total + 24) // 25,
        q=q,
    )


@bp.route("/<resource>/new", methods=["GET", "POST"])
@bp.route("/<resource>/<int:row_id>/edit", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.resource_scope)
def editor(resource, row_id=None):
    _model, title, fields, _ = service.resource(resource)
    row = service.read_resource(resource, row_id) if row_id else None
    values = {key: getattr(row, key) for key in fields} if row else {}
    if row:
        values["expected_version"] = row.version
        if "end_exclusive" in values:
            values["last_date"] = values.pop("end_exclusive") - timedelta(days=1)
        if "is_active" in values:
            values["is_active"] = "true" if values["is_active"] else "false"
        if "homeroom_teacher_id" in values:
            values["homeroom_teacher_id"] = values["homeroom_teacher_id"] or 0
    form = FORMS[resource](data=values)
    fill_choices(form)
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            data = {key: form[key].data for key in fields if key != "end_exclusive"}
            for key, value in data.items():
                if isinstance(value, str):
                    data[key] = value.strip()
            if "end_exclusive" in fields:
                data["start_date"], data["end_exclusive"] = service.interval(
                    form.start_date.data, form.last_date.data
                )
            if "is_active" in data:
                data["is_active"] = data["is_active"] == "true"
            if "homeroom_teacher_id" in data:
                data["homeroom_teacher_id"] = data["homeroom_teacher_id"] or None
            service.save_resource(
                resource,
                data,
                row_id=row_id,
                expected_version=form.expected_version.data,
                reason=form.reason.data,
            )
            return redirect(
                url_for("admin_academic.directory", resource=resource), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title=("Edit " if row else "Create ") + title,
        resource=resource,
        row=row,
        error=error,
    ), status


@bp.route("/profiles/<kind>/new", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.profile_scope)
def register_profile(kind):
    accounts = service.profile_accounts(kind)
    form = ProfileForm()
    form.user_id.choices = [SelectChoice(v, label) for v, label in accounts]
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            service.register_profile(
                kind,
                {
                    k: (
                        form[k].data.strip()
                        if isinstance(form[k].data, str)
                        else form[k].data
                    )
                    for k in ("profile_code", "full_name_kh", "full_name_en", "user_id")
                },
            )
            return redirect(url_for("admin_academic.dashboard"), code=303)
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title="Register " + kind[:-1] + " profile",
        resource=None,
        row=None,
        error=error,
    ), status


@bp.route("/curricula/<int:row_id>/subjects/new", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.curriculum_scope)
def add_offering(row_id):
    row = service.read_resource("curricula", row_id)
    form = OfferingForm(data={"expected_version": row.version})
    fill_choices(form)
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            service.add_offering(
                row_id,
                form.subject_id.data,
                form.is_required.data,
                form.expected_version.data,
            )
            return redirect(
                url_for("admin_academic.directory", resource="curricula"), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title=f"Add subject to curriculum #{row.id}",
        resource="curricula",
        row=row,
        error=error,
    ), status


@bp.get("/classes/<int:section_id>")
@role_required("academic_admin")
@object_required(service.class_scope)
def class_detail(section_id):
    page = page_number()
    section, term, rows, total = enrollment.roster(section_id, page)
    return render_template(
        "admin_academic/roster.html",
        section=section,
        term=term,
        rows=rows,
        total=total,
        page=page,
        pages=(total + 24) // 25,
        today=service.today(),
    )


@bp.route("/classes/<int:section_id>/enroll", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.class_scope)
def enroll(section_id):
    section = service.read_resource("classes", section_id)
    term = service.read_resource("terms", section.term_id)
    form = EnrollmentForm(
        data={
            "start_date": max(term.start_date, service.today()),
            "last_date": term.end_exclusive - timedelta(days=1),
        }
    )
    fill_choices(form)
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            first, end = service.interval(form.start_date.data, form.last_date.data)
            enrollment.enroll(form.student_id.data, section_id, first, end)
            return redirect(
                url_for("admin_academic.class_detail", section_id=section_id), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title="Enroll in " + section.code,
        resource="classes",
        row=None,
        error=error,
    ), status


@bp.route("/enrollments/<int:enrollment_id>/transfer", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.enrollment_scope)
def transfer(enrollment_id):
    old, source, student, options = enrollment.transfer_context(enrollment_id)
    form = TransferForm(
        data={"expected_version": old.version, "effective_date": service.today()}
    )
    form.destination_id.choices = [SelectChoice(v, label) for v, label in options]
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            enrollment.transfer(
                enrollment_id,
                form.destination_id.data,
                form.effective_date.data,
                form.expected_version.data,
            )
            return redirect(
                url_for(
                    "admin_academic.class_detail", section_id=form.destination_id.data
                ),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title=f"Transfer {student.student_code} from {source.code}",
        resource="classes",
        row=None,
        error=error,
    ), status


@bp.get("/parent-links")
@role_required("academic_admin")
def parent_links():
    page = page_number()
    rows, total = service.list_links(page)
    return render_template(
        "admin_academic/parent_links.html",
        rows=rows,
        total=total,
        page=page,
        pages=(total + 24) // 25,
    )


@bp.route("/parent-links/new", methods=["GET", "POST"])
@role_required("academic_admin")
def create_link():
    form = LinkForm()
    fill_choices(form)
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            link_id, version = service.prepare_link(
                {
                    k: form[k].data
                    for k in (
                        "guardian_id",
                        "student_id",
                        "relationship_kh",
                        "relationship_en",
                        "verification_reference",
                        "verified",
                    )
                }
            )
            return redirect(
                url_for(
                    "admin_academic.confirm_link",
                    link_id=link_id,
                    expected_version=version,
                    operation="verify",
                ),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title="Prepare guardian authority",
        resource=None,
        row=None,
        error=error,
    ), status


@bp.route(
    "/parent-links/<int:link_id>/<int:expected_version>/<operation>",
    methods=["GET", "POST"],
)
@role_required("academic_admin")
@object_required(service.link_scope)
@step_up_required(action=service.LINK_ACTION, confirmation_post=True)
def confirm_link(link_id, expected_version, operation):
    link, guardian, student = service.read_link(link_id)
    form = ConfirmationForm()
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            service.confirm_link(link_id, expected_version, operation)
            return redirect(url_for("admin_academic.parent_links"), code=303)
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/confirm_link.html",
        form=form,
        link=link,
        guardian=guardian,
        student=student,
        operation=operation,
        error=error,
    ), status


@bp.route("/import", methods=["GET", "POST"])
@role_required("academic_admin")
def import_upload():
    form = ImportForm()
    form.term_id.choices = [SelectChoice(0, "Select a term for student enrollment")] + [
        SelectChoice(v, label) for v, label in service.choice_data()["term_id"]
    ]
    error, rows, status = None, None, 200
    if form.validate_on_submit():
        try:
            context = {}
            if form.kind.data == "students":
                first, end = service.interval(form.first.data, form.last.data)
                context = {
                    "term_id": form.term_id.data,
                    "first": first.isoformat(),
                    "end": end.isoformat(),
                }
            job_id, rows = imports.create_preview(
                form.upload.data.stream, form.kind.data, context
            )
            if job_id:
                return redirect(
                    url_for("admin_academic.import_preview", job_id=job_id), code=303
                )
            error, status = (
                "Nothing imported. Correct every row error and upload the file again.",
                422,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/import_upload.html",
        form=form,
        error=error,
        rows=rows,
        headers=imports.HEADERS.get(form.kind.data, ()),
        templates=imports.HEADERS,
    ), status


@bp.get("/import/template")
@role_required("academic_admin")
def import_template():
    kind = request.args.get("kind", "")
    if kind not in imports.HEADERS:
        raise BadRequest("Select a supported template.")
    return Response(
        (",".join(imports.HEADERS[kind]) + "\r\n").encode("utf-8-sig"),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="sms-{kind}-template.csv"'
        },
    )


@bp.route("/import/<int:job_id>", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(imports.job_scope)
def import_preview(job_id):
    job = imports.read_job(job_id)
    form = ImportCommitForm()
    rows = job.payload.get("rows", [])
    error, status = None, 200
    if form.validate_on_submit():
        try:
            imports.commit_import(job_id)
            return redirect(
                url_for("admin_academic.import_preview", job_id=job_id), code=303
            )
        except imports.StaleImport as exc:
            error, status, rows = exc.description, 409, exc.rows or rows
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/import_preview.html",
        job=job,
        form=form,
        rows=rows,
        headers=imports.HEADERS[job.kind],
        error=error,
        stale=status == 409,
    ), status


@bp.get("/import/<int:job_id>/summary.csv")
@role_required("academic_admin")
@object_required(imports.job_scope)
def import_summary(job_id):
    content = imports.result_csv(job_id)
    return Response(
        content,
        mimetype="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="sms-import-{job_id}-summary.csv"'
        },
    )


@bp.route("/parent-links/<int:link_id>/review", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.pending_link_scope)
def review_imported_link(link_id):
    link, guardian, student = service.read_link(link_id)
    form = ImportedLinkReviewForm(data={"expected_version": link.version})
    error, status = None, 200
    if form.validate_on_submit():
        try:
            version = service.review_imported_link(
                link_id,
                form.expected_version.data,
                form.verification_reference.data,
                form.verified.data,
            )
            return redirect(
                url_for(
                    "admin_academic.confirm_link",
                    link_id=link_id,
                    expected_version=version,
                    operation="verify",
                ),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title=f"Verify {guardian.guardian_code} → {student.student_code}",
        resource=None,
        row=None,
        error=error,
    ), status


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
    )


@bp.get("/grading")
@role_required("academic_admin")
def grading_home():
    return render_template("admin_academic/grading.html", **grading.grading_home())


@bp.get("/terms/<int:term_id>/policies")
@role_required("academic_admin")
@object_required(grading.term_scope)
def grading_policies(term_id):
    term, rows = grading.policy_directory(term_id)
    return render_template("admin_academic/policies.html", term=term, rows=rows)


@bp.route("/terms/<int:term_id>/policies/new", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(grading.term_scope)
def new_policy(term_id):
    return policy_form(term_id)


@bp.route("/policies/<int:policy_id>/edit", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(grading.policy_scope)
def edit_policy(policy_id):
    context = grading.policy_detail(policy_id)
    return policy_form(context["term"].id, context["policy"])


def policy_form(term_id, policy=None):
    values = {
        "pass_threshold": "50",
        "attendance_warning_threshold": "80",
        "include_excused": True,
    }
    if policy:
        values.update(
            {f"band_{key}": value for key, value in policy.thresholds.items()}
        )
        values.update(
            expected_version=policy.version,
            pass_threshold=str(policy.pass_threshold),
            attendance_warning_threshold=str(policy.attendance_warning_threshold),
            edit_window_hours=policy.attendance_rules.get("edit_window_hours"),
            include_excused=policy.attendance_rules.get("include_excused"),
        )
    form = PolicyForm(data=values)
    error, status = None, 200
    if form.validate_on_submit():
        try:
            key = grading.save_policy(term_id, form.data, policy.id if policy else None)
            return redirect(
                url_for("admin_academic.policy_detail", policy_id=key), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/grading_form.html",
        form=form,
        error=error,
        title="Demonstration grading policy",
        help_text="These are configurable examples, not verified MoEYS rules. This editor keeps policies labeled Demonstration. Final rounding: HALF_UP to 2 decimals; competition ranking; term-end cohort; missing/absent scores block calculation. Late counts fully as attended.",
    ), status


@bp.route("/policies/<int:policy_id>", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(grading.policy_scope)
def policy_detail(policy_id):
    context = grading.policy_detail(policy_id)
    form = PolicySubjectForm(
        data={"policy_version": context["policy"].version, "coefficient": "1"}
    )
    form.curriculum_subject_id.choices = [
        SelectChoice(
            cs.id,
            f"Curriculum {cs.curriculum_id} · {s.code} · {s.name_kh} / {s.name_en}",
        )
        for cs, s in context["available"]
    ]
    error, status = None, 200
    if form.validate_on_submit():
        try:
            grading.save_offering(policy_id, form.data)
            return redirect(
                url_for("admin_academic.policy_detail", policy_id=policy_id), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/policy.html", **context, form=form, error=error
    ), status


@bp.route("/policy-subjects/<int:offering_id>/assessments/new", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(grading.subject_scope)
def new_assessment(offering_id):
    return assessment_form(offering_id)


@bp.route("/assessments/<int:assessment_id>/edit", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(grading.assessment_scope)
def edit_assessment(assessment_id):
    # Resolve a typed assessment under current academic authority before editor data.
    with grading.transaction("academic_admin") as (store, _actor):
        offering_id = grading._row(store, Assessment, assessment_id).policy_subject_id
    return assessment_form(offering_id, assessment_id)


def assessment_form(offering_id, assessment_id=None):
    _offering, policy, _term, exam = grading.assessment_editor(
        offering_id, assessment_id
    )
    initial = {"policy_version": policy.version, "max_score": "100", "weight": "100"}
    if exam:
        initial.update(
            {
                key: getattr(exam, key)
                for key in ("code", "name", "kind", "local_date", "max_score", "weight")
            }
        )
        initial["expected_version"] = exam.version
    form = AssessmentForm(data=initial)
    error, status = None, 200
    if form.validate_on_submit():
        try:
            grading.save_assessment(offering_id, form.data, assessment_id)
            return redirect(
                url_for("admin_academic.policy_detail", policy_id=policy.id), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/grading_form.html",
        form=form,
        error=error,
        title="Common curriculum assessment",
        help_text="Shared across classes using this curriculum subject. Draft totals may be below 100%; freezing requires exactly 100%. Frozen definitions cannot be edited.",
    ), status


@bp.route(
    "/policies/<int:policy_id>/<int:expected_version>/freeze", methods=["GET", "POST"]
)
@role_required("academic_admin")
@object_required(grading.policy_scope)
@step_up_required(action=grading.FREEZE_ACTION, confirmation_post=True)
def freeze_policy(policy_id, expected_version):
    context = grading.policy_detail(policy_id)
    form = ConfirmGradingForm()
    error, status = None, 200
    if form.validate_on_submit():
        try:
            grading.freeze_policy(policy_id, expected_version, form.confirmed.data)
            return redirect(
                url_for("admin_academic.policy_detail", policy_id=policy_id), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/policy.html",
        **context,
        form=form,
        freezing=True,
        expected_version=expected_version,
        error=error,
    ), status


@bp.route("/gradebooks", methods=["GET", "POST"])
@role_required("academic_admin")
def gradebooks():
    form = CreateGradebookForm()
    form.assignment_id.choices = [
        SelectChoice(
            a.id,
            f"{c.code} · {s.code} · {t.full_name_kh} ({a.start_date}–{a.end_exclusive})",
        )
        for a, c, s, t in grading.available_assignments()
    ]
    error, status = None, 200
    if form.validate_on_submit():
        try:
            key = grading.create_gradebook(form.assignment_id.data)
            return redirect(url_for("admin_academic.gradebook", book_id=key), code=303)
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/gradebooks.html",
        rows=grading.list_gradebooks(),
        form=form,
        error=error,
    ), status


@bp.route("/gradebooks/<int:book_id>", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(grading.book_scope)
def gradebook(book_id):
    try:
        assessment_id = (
            int(request.args["assessment"]) if request.args.get("assessment") else None
        )
    except ValueError:
        raise BadRequest("Invalid assessment.") from None
    context = grading.gradebook_detail(book_id, assessment_id)
    form = ReviewGradebookForm(data={"expected_version": context["data"].book.version})
    error, status = None, 200
    if form.validate_on_submit():
        try:
            grading.review_gradebook(
                book_id,
                form.expected_version.data,
                form.operation.data,
                form.reason.data,
            )
            return redirect(
                url_for(
                    "admin_academic.gradebook",
                    book_id=book_id,
                    assessment=context["exam"].id,
                ),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/gradebook.html", **context, form=form, error=error
    ), status


@bp.route("/scores/<int:score_id>/correction", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(grading.score_scope)
def grade_correction(score_id):
    base = grading.correction_editor(score_id)
    form = GradeCorrectionForm(
        data={
            "record_version": base.score.version,
            "book_version": base.data.book.version,
            "previous_correction_id": base.current.correction_id,
            "score": str(base.current.score) if base.current.score is not None else "",
        }
    )
    error, status = None, 200
    if form.validate_on_submit():
        try:
            key = grading.prepare_correction(score_id, form.data)
            return redirect(
                url_for("admin_academic.confirm_grade_correction", correction_id=key),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/grading_form.html",
        form=form,
        error=error,
        title="Prepare submitted-score amendment",
        help_text=f"{base.student.student_code} · {base.student.full_name_kh} · {base.exam.name}. Current: {base.current.status} / {base.current.score}. Maximum: {base.exam.max_score}. Original scores are retained. Use a school-related reason; omit secrets and private medical details.",
        button="Review amendment",
    ), status


@bp.route("/grade-corrections/<int:correction_id>/confirm", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(grading.correction_scope)
@step_up_required(action=grading.CORRECTION_ACTION, confirmation_post=True)
def confirm_grade_correction(correction_id):
    row = grading.correction_review(correction_id)
    form = ConfirmGradingForm()
    error, status = None, 200
    if form.validate_on_submit():
        try:
            book_id = grading.apply_correction(correction_id, form.confirmed.data)
            return redirect(
                url_for("admin_academic.gradebook", book_id=book_id), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/grade_confirmation.html", row=row, form=form, error=error
    ), status


@bp.get("/classes/<int:section_id>/results/preview")
@role_required("academic_admin")
@object_required(grading.class_scope)
def results_preview(section_id):
    return render_template(
        "admin_academic/results_preview.html",
        result=grading.calculate_class_results(section_id),
    )


@bp.get("/publications")
@role_required("academic_admin")
def publications():
    return render_template(
        "admin_academic/publications.html", terms=publication.directory()
    )


@bp.route("/terms/<int:term_id>/publication", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(grading.term_scope)
def prepare_publication(term_id):
    context = publication.preview(term_id)
    form = PublicationForm()
    error, status = None, 200
    if request.method == "GET":
        form.source_digest.data = context["source_digest"]
        for row in context["rows"]:
            form.remarks.append_entry({"student_id": row["student_id"], "remark": ""})
    if form.validate_on_submit():
        try:
            key = publication.stage(term_id, form.data)
            return redirect(
                url_for("admin_academic.confirm_publication", publication_id=key),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/publication_preview.html", data=context, form=form, error=error
    ), status


@bp.route("/publications/<int:publication_id>/confirm", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(publication.publication_scope)
@step_up_required(action=publication.PUBLISH_ACTION, confirmation_post=True)
def confirm_publication(publication_id):
    context = publication.review(publication_id)
    form = ConfirmGradingForm()
    error, status = None, 200
    if form.validate_on_submit():
        try:
            publication.publish(publication_id, form.confirmed.data)
            return redirect(url_for("admin_academic.reports"), code=303)
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/publication_confirm.html", **context, form=form, error=error
    ), status


@bp.get("/reports")
@role_required("academic_admin")
def reports():
    return render_template(
        "admin_academic/reports.html", rows=publication.report_directory()
    )


@bp.get("/reports/<int:result_id>.pdf")
@role_required("academic_admin")
@object_required(pdf.report_scope)
def download_report(result_id):
    return pdf.download(result_id)


@bp.get("/classes/<int:section_id>/reports.zip")
@role_required("academic_admin")
@object_required(pdf.class_scope)
def download_class_reports(section_id):
    return pdf.download_class(section_id)
