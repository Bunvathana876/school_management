"""Grading policies, gradebooks, score corrections, publications, and reports."""

from flask import redirect, render_template, request, url_for
from werkzeug.exceptions import BadRequest
from wtforms.fields.choices import SelectChoice

from app.blueprints.admin_academic.common import ERRORS, bp, failure, fill_choices, page_number
from app.forms.grading import (
    AssessmentForm,
    ConfirmGradingForm,
    CreateGradebookForm,
    GradeCorrectionForm,
    PolicyForm,
    PolicySubjectForm,
    ReviewGradebookForm,
)
from app.forms.publication import PublicationForm
from app.models import Assessment
from app.security.decorators import object_required, role_required, step_up_required
from app.services import grading_service as grading
from app.services import pdf_service as pdf
from app.services import publication_service as publication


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
