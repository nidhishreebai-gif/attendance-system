import click
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from auth.permissions import AccountStatus, Role
from auth.validation import (
    is_valid_email,
    normalize_email,
    normalize_employee_id,
)
from extensions import db


def register_auth_commands(app):
    @app.cli.command("bootstrap-super-admin")
    def bootstrap_super_admin():
        from models import User

        existing_admin = User.query.filter_by(role=Role.SUPER_ADMIN.value).first()
        if existing_admin is not None:
            raise click.ClickException(
                "A Super Admin already exists; bootstrap is one-time only."
            )

        full_name = click.prompt("Full name").strip()
        email = normalize_email(click.prompt("Official college email"))
        phone = click.prompt("Phone number").strip()
        employee_id = normalize_employee_id(click.prompt("Employee ID"))
        department = click.prompt("Department").strip()
        if not full_name or not phone or not employee_id or not department:
            raise click.ClickException("All account details are required.")
        if not is_valid_email(email):
            raise click.ClickException("Enter a valid college email address.")
        if User.query.filter(
            or_(User.email == email, User.employee_id == employee_id)
        ).first():
            raise click.ClickException(
                "An account already uses that email or employee ID."
            )

        password = click.prompt(
            "Password",
            hide_input=True,
            confirmation_prompt=True,
        )
        if len(password) < 12 or len(password) > 128:
            raise click.ClickException(
                "The password must contain between 12 and 128 characters."
            )

        user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            employee_id=employee_id,
            department=department,
            role=Role.SUPER_ADMIN.value,
            status=AccountStatus.ACTIVE.value,
            is_active=True,
        )
        user.set_password(password)
        db.session.add(user)

        try:
            db.session.commit()
        except IntegrityError as error:
            db.session.rollback()
            raise click.ClickException(
                "An account already uses that email or employee ID."
            ) from error

        click.echo("The first Super Admin account was created.")
