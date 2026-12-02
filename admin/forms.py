from flask_wtf import FlaskForm
from wtforms import SelectField, StringField
from wtforms.validators import (
    DataRequired,
    Length,
    Optional,
    ValidationError,
)

from auth.permissions import REQUESTABLE_ROLE_LABELS, REQUESTABLE_ROLES
from auth.validation import is_valid_email
from extensions import db
from models import Student


class StaffDecisionForm(FlaskForm):
    pass


class StaffApprovalForm(StaffDecisionForm):
    authorized_role = SelectField(
        "Approved Role",
        choices={
            role.value: REQUESTABLE_ROLE_LABELS[role]
            for role in sorted(REQUESTABLE_ROLES, key=lambda item: item.value)
        },
        validators=[DataRequired()],
    )


class StudentForm(FlaskForm):
    usn = StringField(
        "USN",
        filters=[lambda value: (value or "").strip().upper()],
        validators=[DataRequired(), Length(max=32)],
    )
    full_name = StringField(
        "Full Name",
        filters=[lambda value: (value or "").strip()],
        validators=[DataRequired(), Length(max=120)],
    )
    email = StringField(
        "Email",
        filters=[lambda value: (value or "").strip()],
        validators=[Optional(), Length(max=254)],
    )
    phone_number = StringField(
        "Phone Number",
        filters=[lambda value: (value or "").strip()],
        validators=[Optional(), Length(max=32)],
    )
    department = StringField(
        "Department",
        filters=[lambda value: (value or "").strip()],
        validators=[Optional(), Length(max=120)],
    )
    semester = StringField(
        "Semester",
        filters=[lambda value: (value or "").strip()],
        validators=[Optional(), Length(max=20)],
    )
    section = StringField(
        "Section",
        filters=[lambda value: (value or "").strip()],
        validators=[Optional(), Length(max=20)],
    )

    def __init__(self, *args, student_id=None, **kwargs):
        self.student_id = student_id
        super().__init__(*args, **kwargs)

    def validate_usn(self, field):
        duplicate = Student.query.filter(
            db.func.lower(Student.usn) == field.data.casefold()
        )
        if self.student_id is not None:
            duplicate = duplicate.filter(Student.id != self.student_id)
        if duplicate.first() is not None:
            raise ValidationError("A student with this USN already exists.")

    def validate_email(self, field):
        if field.data and not is_valid_email(field.data):
            raise ValidationError("Enter a valid email address.")


class StudentDeleteForm(FlaskForm):
    pass
