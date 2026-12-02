from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import login_required, login_user, logout_user
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from auth.forms import LoginForm, StaffRequestForm
from auth.permissions import AccountStatus, RequestStatus, Role
from auth.validation import normalize_email, normalize_employee_id
from extensions import db
from models import StaffRequest, User


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/request-access", methods=["GET", "POST"])
def request_access():
    form = StaffRequestForm()
    if form.validate_on_submit():
        email = normalize_email(form.email.data)
        employee_id = normalize_employee_id(form.employee_id.data)
        duplicate = User.query.filter(
            or_(User.email == email, User.employee_id == employee_id)
        ).first()
        if duplicate:
            flash(
                "An account request already exists for those details.",
                "error",
            )
            return render_template("auth/request_access.html", form=form), 409

        applicant = User(
            full_name=form.full_name.data.strip(),
            email=email,
            phone=form.phone.data.strip(),
            employee_id=employee_id,
            department=form.department.data.strip(),
            role=Role.PENDING.value,
            status=AccountStatus.PENDING.value,
            is_active=False,
        )
        applicant.set_password(form.password.data)
        staff_request = StaffRequest(
            applicant=applicant,
            requested_role=form.requested_role.data,
            status=RequestStatus.PENDING.value,
        )
        db.session.add(applicant)
        db.session.add(staff_request)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash(
                "An account request already exists for those details.",
                "error",
            )
            return render_template("auth/request_access.html", form=form), 409

        flash(
            "Your request was submitted. You can log in after an administrator approves it.",
            "success",
        )
        return redirect(url_for("auth.login"))

    return render_template("auth/request_access.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        email = normalize_email(form.email.data)
        user = User.query.filter_by(email=email).first()
        if (
            user is not None
            and user.status == AccountStatus.ACTIVE.value
            and user.is_active
            and user.check_password(form.password.data)
            and login_user(user)
        ):
            return redirect(url_for("admin.dashboard"))

        flash(
            "Invalid credentials or the account has not been approved.",
            "error",
        )

    return render_template("auth/login.html", form=form)


@auth_bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))