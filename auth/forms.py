from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField
from wtforms.validators import DataRequired, EqualTo, Length, ValidationError

from auth.permissions import REQUESTABLE_ROLE_LABELS, REQUESTABLE_ROLES
from auth.validation import is_valid_email


class StaffRequestForm(FlaskForm):
    full_name = StringField(
        "Full Name",
        validators=[DataRequired(), Length(max=120)],
    )
    email = StringField(
        "Official College Email",
        validators=[DataRequired(), Length(max=254)],
    )
    phone = StringField(
        "Phone Number",
        validators=[DataRequired(), Length(max=32)],
    )
    employee_id = StringField(
        "Employee ID",
        validators=[DataRequired(), Length(max=64)],
    )
    department = StringField(
        "Department",
        validators=[DataRequired(), Length(max=120)],
    )
    requested_role = SelectField(
        "Requested Role",
        choices={
            role.value: REQUESTABLE_ROLE_LABELS[role]
            for role in sorted(REQUESTABLE_ROLES, key=lambda item: item.value)
        },
        validators=[DataRequired()],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=12, max=128)],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo("password", message="Passwords must match."),
        ],
    )

    def validate_email(self, field):
        if not is_valid_email(field.data):
            raise ValidationError("Enter a valid college email address.")


class LoginForm(FlaskForm):
    email = StringField(
        "Official College Email",
        validators=[DataRequired(), Length(max=254)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(max=128)],
    )
