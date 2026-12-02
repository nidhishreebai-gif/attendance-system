from datetime import datetime, timezone

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from admin.forms import (
    StaffApprovalForm,
    StaffDecisionForm,
    StudentDeleteForm,
    StudentForm,
)
from auth.permissions import (
    APPROVAL_ROLES,
    REQUESTABLE_ROLES,
    STUDENT_MANAGEMENT_ROLES,
    AccountStatus,
    RequestStatus,
    Role,
    roles_required,
)
from extensions import db
from models import StaffRequest, Student


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
STUDENT_MANAGEMENT_URL_PREFIX = "/admin/students"
student_management_bp = Blueprint(
    "student_management",
    __name__,
    url_prefix=STUDENT_MANAGEMENT_URL_PREFIX,
)


@admin_bp.get("")
@roles_required(*STUDENT_MANAGEMENT_ROLES)
def dashboard():
    return render_template("admin/dashboard.html")


@student_management_bp.get("")
@roles_required(*STUDENT_MANAGEMENT_ROLES)
def student_management():
    search = request.args.get("q", "").strip()
    students_query = Student.query
    if search:
        search_pattern = f"%{search}%"
        students_query = students_query.filter(
            or_(
                Student.usn.ilike(search_pattern),
                Student.full_name.ilike(search_pattern),
            )
        )
    students = students_query.order_by(Student.usn.asc()).all()
    return render_template(
        "admin/student_management.html",
        students=students,
        search=search,
        form=StudentForm(),
        delete_form=StudentDeleteForm(),
    )


@student_management_bp.post("")
@roles_required(*STUDENT_MANAGEMENT_ROLES)
def create_student():
    form = StudentForm()
    if not form.validate_on_submit():
        search = request.args.get("q", "").strip()
        students = Student.query.order_by(Student.usn.asc()).all()
        return (
            render_template(
                "admin/student_management.html",
                students=students,
                search=search,
                form=form,
                delete_form=StudentDeleteForm(),
            ),
            400,
        )

    student = Student()
    form.populate_obj(student)
    db.session.add(student)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        form.usn.errors.append("A student with this USN already exists.")
        students = Student.query.order_by(Student.usn.asc()).all()
        return (
            render_template(
                "admin/student_management.html",
                students=students,
                search="",
                form=form,
                delete_form=StudentDeleteForm(),
            ),
            409,
        )

    flash("Student added successfully.", "success")
    return redirect(url_for("student_management.student_management"))


@student_management_bp.route("/<int:student_id>/edit", methods=["GET", "POST"])
@roles_required(*STUDENT_MANAGEMENT_ROLES)
def edit_student(student_id: int):
    student = db.session.get(Student, student_id)
    if student is None:
        abort(404)

    form = StudentForm(student_id=student.id, obj=student)
    if form.validate_on_submit():
        form.populate_obj(student)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            form.usn.errors.append("A student with this USN already exists.")
            return render_template("admin/student_form.html", form=form), 409
        flash("Student details updated successfully.", "success")
        return redirect(url_for("student_management.student_management"))

    response = render_template("admin/student_form.html", form=form)
    return response, 400 if request.method == "POST" else 200


@student_management_bp.post("/<int:student_id>/delete")
@roles_required(*STUDENT_MANAGEMENT_ROLES)
def delete_student(student_id: int):
    form = StudentDeleteForm()
    if not form.validate_on_submit():
        abort(400)

    student = db.session.get(Student, student_id)
    if student is None:
        abort(404)
    db.session.delete(student)
    db.session.commit()
    flash("Student deleted successfully.", "success")
    return redirect(url_for("student_management.student_management"))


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
        approval_forms={
            staff_request.id: StaffApprovalForm(
                data={"authorized_role": staff_request.requested_role}
            )
            for staff_request in pending_requests
        },
    )


def _review_request(request_id: int, decision: RequestStatus):
    form = (
        StaffApprovalForm()
        if decision is RequestStatus.APPROVED
        else StaffDecisionForm()
    )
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

    if decision is RequestStatus.APPROVED:
        try:
            approved_role = Role(form.authorized_role.data)
        except (TypeError, ValueError):
            abort(400)
        if approved_role not in REQUESTABLE_ROLES:
            abort(400)

    staff_request.status = decision.value
    staff_request.reviewed_by_id = current_user.id
    staff_request.reviewed_at = datetime.now(timezone.utc)

    if decision is RequestStatus.APPROVED:
        staff_request.applicant.role = approved_role.value
        staff_request.applicant.status = AccountStatus.ACTIVE.value
        staff_request.applicant.is_active = True
        flash("The staff account request was accepted.", "success")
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