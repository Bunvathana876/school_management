"""Bounded academic setup inputs; dates displayed as inclusive business dates."""

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    IntegerField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.fields.choices import SelectChoice
from wtforms.validators import InputRequired, Length, NumberRange, Optional, Regexp


def choices(*values):
    return [SelectChoice(v, v.replace("_", " ").title()) for v in values]


def text_field(label, maximum=100, optional=False):
    return StringField(
        label,
        filters=[lambda value: value.strip() if isinstance(value, str) else value],
        validators=[
            Optional() if optional else InputRequired(),
            Length(min=0 if optional else 1, max=maximum),
        ],
    )


def code_field(label="Code"):
    return StringField(
        label,
        validators=[
            InputRequired(),
            Length(max=40),
            Regexp(
                r"^[A-Z0-9][A-Z0-9-]*$",
                message="Use uppercase letters, digits and hyphens.",
            ),
        ],
    )


def reference(label, optional=False):
    return SelectField(
        label,
        coerce=int,
        choices=[],
        validators=[Optional() if optional else InputRequired()],
    )


class EditorForm(FlaskForm):
    expected_version = IntegerField(
        "Version", validators=[Optional(), NumberRange(min=1, max=2147483647)]
    )
    reason = SelectField(
        "Reason",
        choices=choices("initial_setup", "approved_correction", "archive", "restore"),
        validators=[InputRequired()],
    )
    submit = SubmitField("Save changes")


class YearForm(EditorForm):
    code = code_field()
    name = text_field("Academic year name")
    start_date = DateField("First date", validators=[InputRequired()])
    last_date = DateField("Last date (included)", validators=[InputRequired()])
    is_current = BooleanField("Current academic year")
    status = SelectField(
        "State", choices=choices("setup", "open", "closed", "archived")
    )


class TermForm(EditorForm):
    academic_year_id = reference("Academic year")
    code = code_field()
    name = text_field("Term / calendar name")
    program_type = SelectField(
        "Program type", choices=choices("k12_khmer", "short_course")
    )
    start_date = DateField("First date", validators=[InputRequired()])
    last_date = DateField("Last date (included)", validators=[InputRequired()])
    status = SelectField("State", choices=choices("setup", "open", "archived"))


class ActiveForm(EditorForm):
    is_active = SelectField(
        "Availability",
        choices=[SelectChoice("true", "Active"), SelectChoice("false", "Archived")],
        default="true",
    )


class GradeForm(ActiveForm):
    code = code_field()
    name_kh = text_field("Khmer name")
    name_en = text_field("English name")
    education_level = SelectField(
        "Education level",
        choices=choices("primary", "lower_secondary", "upper_secondary"),
    )
    ordinal = IntegerField(
        "Grade order", validators=[InputRequired(), NumberRange(min=1, max=32767)]
    )


class CurriculumForm(ActiveForm):
    grade_level_id = reference("Grade level")
    stream = SelectField(
        "Stream", choices=choices("general", "science", "social_science")
    )
    curriculum_version = IntegerField(
        "Curriculum version",
        default=1,
        validators=[InputRequired(), NumberRange(min=1, max=2147483647)],
    )
    effective_date = DateField("Effective from", validators=[InputRequired()])


class SubjectForm(ActiveForm):
    code = code_field()
    name_kh = text_field("Khmer name", 150)
    name_en = text_field("English name", 150)


class RoomForm(ActiveForm):
    room_code = code_field("Room code")
    label = text_field("Room name")
    building = text_field("Building", optional=True)
    capacity = IntegerField(
        "Capacity", validators=[InputRequired(), NumberRange(min=1, max=10000)]
    )


class SectionForm(EditorForm):
    code = code_field("Class code")
    name_kh = text_field("Khmer class name", 150)
    name_en = text_field("English class name", 150, optional=True)
    term_id = reference("K–12 term")
    curriculum_id = reference("Curriculum version")
    homeroom_teacher_id = reference("Homeroom teacher", optional=True)
    default_room_id = reference("Default classroom")
    max_students = IntegerField(
        "Maximum students", validators=[InputRequired(), NumberRange(min=1, max=10000)]
    )
    status = SelectField("State", choices=choices("active", "archived"))


class ProfileForm(FlaskForm):
    profile_code = code_field("Stable school profile code")
    full_name_kh = text_field("Khmer full name", 150)
    full_name_en = text_field("English full name", 150, optional=True)
    user_id = reference("Existing login account (optional)", optional=True)
    submit = SubmitField("Register profile")


class OfferingForm(FlaskForm):
    expected_version = IntegerField(
        "Curriculum version check",
        validators=[InputRequired(), NumberRange(min=1, max=2147483647)],
    )
    subject_id = reference("Subject")
    is_required = BooleanField("Required subject", default=True)
    submit = SubmitField("Add subject offering")


class EnrollmentForm(FlaskForm):
    student_id = reference("Student profile")
    start_date = DateField("First date in this class", validators=[InputRequired()])
    last_date = DateField("Last date (included)", validators=[InputRequired()])
    submit = SubmitField("Enroll student")


class TransferForm(FlaskForm):
    expected_version = IntegerField(
        "Version", validators=[InputRequired(), NumberRange(min=1, max=2147483647)]
    )
    destination_id = reference("Destination class")
    effective_date = DateField(
        "First date in destination class", validators=[InputRequired()]
    )
    confirmed = BooleanField(
        "I have reviewed the effective date and destination.",
        validators=[InputRequired()],
    )
    submit = SubmitField("Transfer student")


class LinkForm(FlaskForm):
    guardian_id = reference("Guardian profile")
    student_id = reference("Student profile")
    relationship_kh = text_field("Relationship in Khmer", 80)
    relationship_en = text_field("Relationship in English", 80, optional=True)
    verification_reference = StringField(
        "School verification reference (no identity document details)",
        validators=[
            InputRequired(),
            Length(min=3, max=120),
            Regexp(r"^[A-Za-z0-9][A-Za-z0-9._/-]+$"),
        ],
    )
    verified = BooleanField(
        "I have checked guardian authority under the school verification procedure.",
        validators=[InputRequired()],
    )
    submit = SubmitField("Review guardian access")


class ConfirmationForm(FlaskForm):
    confirmed = BooleanField(
        "I have reviewed this exact guardian access change.",
        validators=[InputRequired()],
    )
    submit = SubmitField("Confirm access change")


FORMS = {
    "years": YearForm,
    "terms": TermForm,
    "grades": GradeForm,
    "curricula": CurriculumForm,
    "subjects": SubjectForm,
    "classrooms": RoomForm,
    "classes": SectionForm,
}
