from enum import Enum
from functools import wraps

from flask import abort
from flask_login import current_user, login_required


class Role(str, Enum):
    PENDING = "pending"
    SUPER_ADMIN = "super_admin"
    COLLEGE_ADMIN = "college_admin"
    HOD = "hod"
    FACULTY = "faculty"
    COLLEGE_STAFF = "college_staff"
    STUDENT = "student"


class AccountStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    REJECTED = "rejected"


class RequestStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


STUDENT_MANAGEMENT_ROLES = frozenset(
    {
        Role.SUPER_ADMIN,
        Role.COLLEGE_ADMIN,
        Role.HOD,
        Role.FACULTY,
        Role.COLLEGE_STAFF,
    }
)
APPROVAL_ROLES = frozenset({Role.SUPER_ADMIN})
REQUESTABLE_ROLES = frozenset(
    {Role.FACULTY, Role.HOD, Role.COLLEGE_STAFF}
)
REQUESTABLE_ROLE_LABELS = {
    Role.FACULTY: "Faculty / Teacher",
    Role.HOD: "HOD",
    Role.COLLEGE_STAFF: "College Staff",
}


def has_any_role(user: object, roles: frozenset[Role]) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False

    role = getattr(user, "role", None)
    if isinstance(role, str):
        try:
            role = Role(role.strip().casefold())
        except ValueError:
            return False

    return isinstance(role, Role) and role in roles


def can_manage_students(user: object) -> bool:
    return has_any_role(user, STUDENT_MANAGEMENT_ROLES)


def can_review_staff_requests(user: object) -> bool:
    return has_any_role(user, APPROVAL_ROLES)


def roles_required(*roles: Role):
    allowed_roles = frozenset(roles)

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if not has_any_role(current_user, allowed_roles):
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator
