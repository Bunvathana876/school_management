"""Explicit CSV context and CSRF-protected final confirmation."""

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import BooleanField, DateField, IntegerField, SelectField, SubmitField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import InputRequired, NumberRange, Optional

from app.forms.academic import LinkForm


class ImportForm(FlaskForm):
    kind = SelectField(
        "Import type",
        choices=[
            SelectChoice("students", "Students + K–12 enrollment"),
            SelectChoice("teachers", "Teacher profiles"),
            SelectChoice("parent_links", "Guardian profiles + pending relationships"),
        ],
        validators=[InputRequired()],
    )
    upload = FileField(
        "CSV UTF-8 file",
        validators=[FileRequired(), FileAllowed(["csv"], "Choose a .csv file.")],
    )
    term_id = SelectField(
        "K–12 term (students only)", choices=[], coerce=int, validators=[Optional()]
    )
    first = DateField("Enrollment first date (students only)", validators=[Optional()])
    last = DateField(
        "Enrollment last date, included (students only)", validators=[Optional()]
    )
    submit = SubmitField("Validate & preview")


class ImportCommitForm(FlaskForm):
    confirmed = BooleanField(
        "I have reviewed every row and the enrollment dates. Commit the entire import.",
        validators=[InputRequired()],
    )
    submit = SubmitField("Commit all rows")


class ImportedLinkReviewForm(FlaskForm):
    expected_version = IntegerField(
        "Version", validators=[InputRequired(), NumberRange(min=1, max=2147483647)]
    )
    verification_reference = LinkForm.verification_reference
    verified = LinkForm.verified
    submit = SubmitField("Review guardian access")
