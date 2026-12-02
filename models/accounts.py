from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy import CheckConstraint
from werkzeug.security import check_password_hash, generate_password_hash

from auth.permissions import AccountStatus, RequestStatus, Role
from extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'active', 'rejected')",
            name="ck_users_status",
        ),
        CheckConstraint(
            "role IN ('pending', 'super_admin', 'college_admin', 'hod', "
            "'faculty', 'college_staff', 'student')",
            name="ck_users_role",
        ),
        CheckConstraint(
            "(is_active = true AND status = 'active') OR "
            "(is_active = false AND status IN ('pending', 'rejected'))",
            name="ck_users_active_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(32), nullable=False)
    employee_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    department = db.Column(db.String(120), nullable=False)
    role = db.Column(
        db.String(32),
        nullable=False,
        default=Role.PENDING.value,
    )
    status = db.Column(
        db.String(16),
        nullable=False,
        default=AccountStatus.PENDING.value,
    )
    password_hash = db.Column(db.String(256), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    staff_request = db.relationship(
        "StaffRequest",
        back_populates="applicant",
        foreign_keys="StaffRequest.user_id",
        uselist=False,
    )
    reviewed_requests = db.relationship(
        "StaffRequest",
        back_populates="reviewed_by",
        foreign_keys="StaffRequest.reviewed_by_id",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class StaffRequest(db.Model):
    __tablename__ = "staff_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_staff_requests_status",
        ),
        CheckConstraint(
            "requested_role IN ('faculty', 'hod', 'college_staff')",
            name="ck_staff_requests_requested_role",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        unique=True,
    )
    requested_role = db.Column(db.String(32), nullable=False)
    status = db.Column(
        db.String(16),
        nullable=False,
        default=RequestStatus.PENDING.value,
        index=True,
    )
    submitted_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    reviewed_at = db.Column(db.DateTime(timezone=True))

    applicant = db.relationship(
        "User",
        back_populates="staff_request",
        foreign_keys=[user_id],
    )
    reviewed_by = db.relationship(
        "User",
        back_populates="reviewed_requests",
        foreign_keys=[reviewed_by_id],
    )
