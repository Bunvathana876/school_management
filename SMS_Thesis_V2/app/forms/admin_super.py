"""Administrative inputs are bounded; proposals contain no credential fields."""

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

ROLE_CHOICES = [
    SelectChoice(role, role.replace("_", " ").title())
    for role in ("super_admin", "academic_admin", "teacher", "student", "parent")
]
REASONS = {
    "provision": "Approved account provisioning",
    "role_correction": "Approved role correction",
    "departure": "School departure or end of duties",
    "suspension": "Approved access suspension",
    "reactivation": "Verified account reactivation",
    "reset": "School-assisted identity verification completed for password reset",
}


class UserFilterForm(FlaskForm):
    q = StringField(
        "Code or linked profile name", validators=[Optional(), Length(max=100)]
    )
    role = SelectField(
        "Role", choices=[SelectChoice("", "All roles")] + ROLE_CHOICES, default=""
    )
    is_active = SelectField(
        "Status",
        choices=[
            SelectChoice("", "All statuses"),
            SelectChoice("true", "Active"),
            SelectChoice("false", "Inactive"),
        ],
        default="",
    )
    page = IntegerField("Page", default=1, validators=[NumberRange(min=1, max=100000)])


class CreateUserForm(FlaskForm):
    role = SelectField(
        "Role", choices=ROLE_CHOICES, default="teacher", validators=[InputRequired()]
    )
    login_email = StringField(
        "Account email (optional)",
        validators=[
            Optional(),
            Length(max=254),
            Regexp(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", message="Enter an email address."),
        ],
    )
    verified = BooleanField(
        "I have verified this person and their approved role using the school procedure.",
        validators=[InputRequired()],
    )
    submit = SubmitField("Review account")


class EditUserForm(FlaskForm):
    expected_version = IntegerField(
        "Version", validators=[InputRequired(), NumberRange(min=1)]
    )
    role = SelectField("Role", choices=ROLE_CHOICES, validators=[InputRequired()])
    is_active = SelectField(
        "Status",
        choices=[SelectChoice("true", "Active"), SelectChoice("false", "Inactive")],
        validators=[InputRequired()],
    )
    reason = SelectField(
        "Reason",
        choices=[
            SelectChoice(k, REASONS[k])
            for k in ("role_correction", "departure", "suspension", "reactivation")
        ],
        validators=[InputRequired()],
    )
    submit = SubmitField("Review changes")


class ResetUserForm(FlaskForm):
    expected_version = IntegerField(
        "Version", validators=[InputRequired(), NumberRange(min=1)]
    )
    verified = BooleanField(
        "I have verified the account holder using the school identity-recovery procedure.",
        validators=[InputRequired()],
    )
    submit = SubmitField("Review password reset")


class ConfirmActionForm(FlaskForm):
    confirmed = BooleanField(
        "I have reviewed this exact action and want to apply it.",
        validators=[InputRequired()],
    )
    submit = SubmitField("Confirm and apply")


class AuditFilterForm(FlaskForm):
    actor = StringField("Actor user code", validators=[Optional(), Length(max=40)])
    action = StringField(
        "Action", validators=[Optional(), Length(max=64), Regexp(r"^[A-Za-z0-9_.-]+$")]
    )
    target_table = StringField(
        "Target table", validators=[Optional(), Length(max=64), Regexp(r"^[a-z_]+$")]
    )
    date_from = DateField("From (Phnom Penh)", validators=[Optional()])
    date_to = DateField("Through (Phnom Penh)", validators=[Optional()])
    page = IntegerField("Page", default=1, validators=[NumberRange(min=1, max=100000)])

    def validate(self, extra_validators=None):
        valid = super().validate(extra_validators)
        if (
            valid
            and self.date_from.data
            and self.date_to.data
            and self.date_from.data > self.date_to.data
        ):
            self.date_to.errors.append("End date must follow the start date.")
            return False
        return valid
