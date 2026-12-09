"""Bounded authentication forms; passwords are never echoed back to the browser."""

from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import EqualTo, InputRequired, Length, Optional, Regexp


class LoginForm(FlaskForm):
    identifier = StringField(
        "User code or account email", validators=[InputRequired(), Length(max=254)]
    )
    password = PasswordField("Password", validators=[InputRequired(), Length(max=256)])
    submit = SubmitField("Sign in")


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField(
        "Current password", validators=[InputRequired(), Length(max=256)]
    )
    new_password = PasswordField(
        "New password", validators=[InputRequired(), Length(min=15, max=256)]
    )
    confirm_password = PasswordField(
        "Confirm new password",
        validators=[
            InputRequired(),
            EqualTo("new_password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Change password")


class CodeForm(FlaskForm):
    code = StringField(
        "6-digit authenticator code",
        validators=[
            InputRequired(),
            Regexp(r"^[0-9]{6}$", message="Enter exactly six digits."),
        ],
    )
    submit = SubmitField("Verify code")


class StepUpForm(FlaskForm):
    password = PasswordField("Password", validators=[InputRequired(), Length(max=256)])
    code = StringField(
        "6-digit authenticator code",
        validators=[
            Optional(),
            Regexp(r"^[0-9]{6}$", message="Enter exactly six digits."),
        ],
    )
    submit = SubmitField("Verify and continue")


class ActionForm(FlaskForm):
    submit = SubmitField("Continue")
