"""Server-validated policy and gradebook forms; decimal inputs stay strings."""

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    FieldList,
    Form,
    FormField,
    IntegerField,
    SelectField,
    StringField,
    TextAreaField,
)
from wtforms.fields.choices import SelectChoice
from wtforms.validators import InputRequired, Length, NumberRange, Optional
from wtforms.widgets import HiddenInput

from app.services.grading_service import KINDS, MAX_ROWS, STATES


def version(label="Expected version", optional=False):
    return IntegerField(
        label,
        widget=HiddenInput(),
        validators=[
            Optional() if optional else InputRequired(),
            NumberRange(min=1, max=2147483647),
        ],
    )


def identifier(label):
    return IntegerField(
        label,
        widget=HiddenInput(),
        validators=[InputRequired(), NumberRange(min=1, max=2**63 - 1)],
    )


def decimal_field(label):
    return StringField(
        label,
        validators=[InputRequired(), Length(max=32)],
        render_kw={"inputmode": "decimal"},
    )


class PolicyForm(FlaskForm):
    expected_version = version(optional=True)
    band_A = IntegerField(
        "A minimum (%)",
        default=90,
        validators=[InputRequired(), NumberRange(min=0, max=100)],
    )
    band_B = IntegerField(
        "B minimum (%)",
        default=80,
        validators=[InputRequired(), NumberRange(min=0, max=100)],
    )
    band_C = IntegerField(
        "C minimum (%)",
        default=70,
        validators=[InputRequired(), NumberRange(min=0, max=100)],
    )
    band_D = IntegerField(
        "D minimum (%)",
        default=60,
        validators=[InputRequired(), NumberRange(min=0, max=100)],
    )
    band_E = IntegerField(
        "E minimum (%)",
        default=50,
        validators=[InputRequired(), NumberRange(min=0, max=100)],
    )
    band_F = IntegerField(
        "F minimum (%)",
        default=0,
        validators=[InputRequired(), NumberRange(min=0, max=0)],
    )
    pass_threshold = decimal_field("Passing average (%)")
    attendance_warning_threshold = decimal_field("Low-attendance warning (%)")
    edit_window_hours = IntegerField(
        "Attendance edit window (hours after lesson end)",
        default=48,
        validators=[InputRequired(), NumberRange(min=1, max=8760)],
    )
    include_excused = BooleanField(
        "Include excused sessions in the attendance denominator"
    )


class PolicySubjectForm(FlaskForm):
    policy_version = version()
    curriculum_subject_id = SelectField(
        "Curriculum subject", coerce=int, validators=[InputRequired()]
    )
    coefficient = decimal_field("Subject coefficient")


class AssessmentForm(FlaskForm):
    expected_version = version(optional=True)
    policy_version = version()
    code = StringField("Assessment code", validators=[InputRequired(), Length(max=40)])
    name = StringField("Assessment name", validators=[InputRequired(), Length(max=150)])
    kind = SelectField(
        "Type",
        choices=[SelectChoice(v, v.replace("_", " ").title()) for v in KINDS],
        validators=[InputRequired()],
    )
    local_date = DateField("Assessment date", validators=[InputRequired()])
    max_score = decimal_field("Maximum score")
    weight = decimal_field("Weight (%)")


class ConfirmGradingForm(FlaskForm):
    confirmed = BooleanField(
        "I reviewed and confirm this exact change.", validators=[InputRequired()]
    )


class ScoreForm(Form):
    enrollment_id = identifier("Enrollment")
    expected_version = version(optional=True)
    status = SelectField(
        "Score state",
        choices=[
            SelectChoice(v, "Absent (unresolved)" if v == "absent" else v.title())
            for v in STATES
        ],
        validators=[InputRequired()],
    )
    score = StringField(
        "Score",
        validators=[Optional(), Length(max=32)],
        render_kw={"inputmode": "decimal"},
    )


class GradeEntryForm(FlaskForm):
    expected_version = version()
    marks = FieldList(FormField(ScoreForm), max_entries=MAX_ROWS)


class GradebookActionForm(FlaskForm):
    expected_version = version()
    confirmed = BooleanField(
        "I reviewed all assessments and confirm submission.",
        validators=[InputRequired()],
    )


class ReviewGradebookForm(FlaskForm):
    expected_version = version()
    operation = SelectField(
        "Review decision",
        choices=[
            SelectChoice("approve", "Approve"),
            SelectChoice("return", "Return to teacher"),
        ],
        validators=[InputRequired()],
    )
    reason = TextAreaField(
        "Review reason", validators=[InputRequired(), Length(min=10, max=500)]
    )


class CreateGradebookForm(FlaskForm):
    assignment_id = SelectField(
        "Teaching assignment", coerce=int, validators=[InputRequired()]
    )


class GradeCorrectionForm(FlaskForm):
    record_version = version()
    book_version = version()
    previous_correction_id = IntegerField(
        widget=HiddenInput(), validators=[Optional(), NumberRange(min=1, max=2**63 - 1)]
    )
    score = decimal_field("Corrected recorded score")
    reason = TextAreaField(
        "Reason for grade override",
        validators=[InputRequired(), Length(min=10, max=500)],
    )
