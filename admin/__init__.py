from datetime import datetime, timezone

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user

from admin.forms import StaffDecisionForm
from auth.permissions import (
    APPROVAL_ROLES,
    REQUESTABLE_ROLES,
    AccountStatus,
    RequestStatus,
    Role,
    roles_required,
)
from extensions import db
from models import StaffRequest


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
STUDENT_MANAGEMENT_URL_PREFIX = "/admin/students"
student_management_bp = Blueprint(
    "student_management",
    __name__,
    url_prefix=STUDENT_MANAGEMENT_URL_PREFIX,
)


@admin_bp.get("")
def dashboard():
    return render_template("admin/dashboard.html")


@student_management_bp.get("")
def student_management():
    return render_template("admin/student_management.html")


@admin_bp.get("/staff-requests")
@roles_required(*APPROVAL_ROLES)
def staff_requests():
    pending_requests = (
        StaffRequest.query.filter_by(status=RequestStatus.PENDING.value)
        .order_by(StaffRequest.submitted_at.asc())
        .all()
    )
    reviewed_requests = (
        StaffRequest.query.filter(
            StaffRequest.status != RequestStatus.PENDING.value
        )
        .order_by(StaffRequest.reviewed_at.desc())
        .all()
    )
    return render_template(
        "admin/staff_requests.html",
        pending_requests=pending_requests,
        reviewed_requests=reviewed_requests,
        decision_form=StaffDecisionForm(),
    )


def _review_request(request_id: int, decision: RequestStatus):
    form = StaffDecisionForm()
    if not form.validate_on_submit():
        abort(400)

    staff_request = db.session.get(StaffRequest, request_id)
    if staff_request is None:
        abort(404)
    if staff_request.applicant.id == current_user.id:
        abort(403)
    if staff_request.status != RequestStatus.PENDING.value:
        abort(409)

    try:
        applicant_role = Role(staff_request.requested_role)
    except ValueError:
        abort(409)
    if applicant_role not in REQUESTABLE_ROLES:
        abort(409)

    staff_request.status = decision.value
    staff_request.reviewed_by_id = current_user.id
    staff_request.reviewed_at = datetime.now(timezone.utc)

    if decision is RequestStatus.APPROVED:
        staff_request.applicant.role = applicant_role.value
        staff_request.applicant.status = AccountStatus.ACTIVE.value
        staff_request.applicant.is_active = True
        flash("The staff account request was approved.", "success")
    else:
        staff_request.applicant.status = AccountStatus.REJECTED.value
        staff_request.applicant.is_active = False
        flash("The staff account request was rejected.", "success")

    db.session.commit()
    return redirect(url_for("admin.staff_requests"))


@admin_bp.post("/staff-requests/<int:request_id>/approve")
@roles_required(*APPROVAL_ROLES)
def approve_staff_request(request_id: int):
    return _review_request(request_id, RequestStatus.APPROVED)


@admin_bp.post("/staff-requests/<int:request_id>/reject")
@roles_required(*APPROVAL_ROLES)
def reject_staff_request(request_id: int):
    return _review_request(request_id, RequestStatus.REJECTED)