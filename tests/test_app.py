import re
import unittest

from sqlalchemy import inspect
from werkzeug.security import check_password_hash

from app import create_app
from auth.permissions import AccountStatus, RequestStatus, Role
from extensions import db, login_manager
from models import StaffRequest, Student, User


class ApplicationSetupTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            }
        )
        with self.app.app_context():
            db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    @staticmethod
    def csrf_token(response):
        match = re.search(
            r'name="csrf_token"[^>]*value="([^"]+)"',
            response.get_data(as_text=True),
        )
        if match is None:
            raise AssertionError("The page did not render a CSRF token.")
        return match.group(1)

    def form_token(self, client, path):
        response = client.get(path)
        self.assertEqual(response.status_code, 200)
        return self.csrf_token(response)

    def submit_staff_request(
        self,
        client,
        *,
        email="faculty@college.edu",
        employee_id="emp-100",
        requested_role=Role.FACULTY.value,
        password="StaffPassword123!",
    ):
        token = self.form_token(client, "/auth/request-access")
        return client.post(
            "/auth/request-access",
            data={
                "csrf_token": token,
                "full_name": "Faculty Applicant",
                "email": email,
                "phone": "+1 555 0100",
                "employee_id": employee_id,
                "department": "Science",
                "requested_role": requested_role,
                "password": password,
                "confirm_password": password,
            },
        )

    def login(self, client, email, password):
        token = self.form_token(client, "/auth/login")
        return client.post(
            "/auth/login",
            data={"csrf_token": token, "email": email, "password": password},
        )

    def create_active_user(
        self,
        *,
        full_name,
        email,
        employee_id,
        role,
        password="ActiveAccount123!",
    ):
        user = User(
            full_name=full_name,
            email=email,
            phone="+1 555 0101",
            employee_id=employee_id,
            department="Administration",
            role=role.value,
            status=AccountStatus.ACTIVE.value,
            is_active=True,
        )
        user.set_password(password)
        with self.app.app_context():
            db.session.add(user)
            db.session.commit()
            return user.id

    def test_existing_homepage_and_dashboard_are_preserved(self):
        home_response = self.client.get("/")

        self.assertEqual(home_response.status_code, 200)
        self.assertIn(
            "Welcome to Smart Attendance System",
            home_response.get_data(as_text=True),
        )
        self.create_active_user(
            full_name="Dashboard Staff",
            email="dashboard-staff@college.edu",
            employee_id="dashboard-staff-001",
            role=Role.FACULTY,
        )
        self.login(
            self.client,
            "dashboard-staff@college.edu",
            "ActiveAccount123!",
        )
        dashboard_response = self.client.get("/admin")
        self.assertEqual(dashboard_response.status_code, 200)
        self.assertIn(
            "<title>Admin Dashboard</title>",
            dashboard_response.get_data(as_text=True),
        )

    def test_database_and_security_extensions_are_initialized(self):
        with self.app.app_context():
            self.assertEqual(db.engine.dialect.name, "sqlite")
            self.assertEqual(
                set(inspect(db.engine).get_table_names()),
                {"users", "staff_requests", "students"},
            )
        self.assertIs(self.app.login_manager, login_manager)
        self.assertEqual(login_manager.login_view, "auth.login")
        self.assertEqual(login_manager.session_protection, "strong")
        self.assertIn("csrf", self.app.extensions)
        self.assertIn("migrate", self.app.extensions)

    def test_feature_blueprints_and_routes_are_registered(self):
        self.assertEqual(
            set(self.app.blueprints),
            {
                "auth",
                "admin",
                "student_management",
                "faculty",
                "student",
                "attendance",
            },
        )
        routes = {rule.rule for rule in self.app.url_map.iter_rules()}
        self.assertTrue(
            {
                "/",
                "/admin",
                "/admin/students",
                "/admin/staff-requests",
                "/auth/request-access",
                "/auth/login",
                "/auth/logout",
                "/static/<path:filename>",
            }.issubset(routes)
        )
        self.assertEqual(self.client.get("/auth/register").status_code, 404)

    def test_staff_request_submission_hashes_password_and_rejects_duplicates(self):
        response = self.submit_staff_request(self.client)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/auth/login", response.headers["Location"])

        with self.app.app_context():
            user = User.query.filter_by(email="faculty@college.edu").one()
            staff_request = StaffRequest.query.filter_by(user_id=user.id).one()
            self.assertEqual(user.status, AccountStatus.PENDING.value)
            self.assertFalse(user.is_active)
            self.assertEqual(user.role, Role.PENDING.value)
            self.assertNotEqual(user.password_hash, "StaffPassword123!")
            self.assertTrue(
                check_password_hash(user.password_hash, "StaffPassword123!")
            )
            self.assertEqual(staff_request.status, RequestStatus.PENDING.value)
            self.assertEqual(
                staff_request.requested_role,
                Role.FACULTY.value,
            )

        duplicate_email = self.submit_staff_request(
            self.client,
            email="FACULTY@COLLEGE.EDU",
            employee_id="emp-101",
        )
        duplicate_employee = self.submit_staff_request(
            self.client,
            email="another@college.edu",
            employee_id="EMP-100",
        )
        privileged_role = self.submit_staff_request(
            self.client,
            email="admin-applicant@college.edu",
            employee_id="admin-applicant",
            requested_role=Role.COLLEGE_ADMIN.value,
        )
        super_admin_role = self.submit_staff_request(
            self.client,
            email="super-admin-applicant@college.edu",
            employee_id="super-admin-applicant",
            requested_role=Role.SUPER_ADMIN.value,
        )
        self.assertEqual(duplicate_email.status_code, 409)
        self.assertEqual(duplicate_employee.status_code, 409)
        self.assertEqual(privileged_role.status_code, 200)
        self.assertEqual(super_admin_role.status_code, 200)
        with self.app.app_context():
            self.assertEqual(User.query.count(), 1)
            self.assertEqual(StaffRequest.query.count(), 1)

    def test_pending_user_cannot_log_in_and_csrf_is_required(self):
        self.submit_staff_request(self.client)
        pending_login = self.login(
            self.client,
            "faculty@college.edu",
            "StaffPassword123!",
        )
        self.assertEqual(pending_login.status_code, 200)
        self.assertEqual(self.client.get("/admin").status_code, 302)
        self.assertEqual(self.client.get("/admin/students").status_code, 403)
        with self.client.session_transaction() as session:
            self.assertNotIn("_user_id", session)

        response = self.client.post(
            "/auth/request-access",
            data={
                "full_name": "No Token",
                "email": "no-token@college.edu",
                "phone": "555-0100",
                "employee_id": "no-token",
                "department": "Science",
                "requested_role": Role.FACULTY.value,
                "password": "StaffPassword123!",
                "confirm_password": "StaffPassword123!",
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_admin_can_approve_and_reject_staff_requests(self):
        self.submit_staff_request(self.client)
        runner = self.app.test_cli_runner()
        bootstrap_result = runner.invoke(
            args=["bootstrap-super-admin"],
            input=(
                "First Administrator\n"
                "admin@college.edu\n"
                "+1 555 0199\n"
                "admin-001\n"
                "Administration\n"
                "AdminSecurePassword123!\n"
                "AdminSecurePassword123!\n"
            ),
        )
        self.assertEqual(
            bootstrap_result.exit_code,
            0,
            bootstrap_result.output,
        )
        repeated_bootstrap = runner.invoke(args=["bootstrap-super-admin"])
        self.assertNotEqual(repeated_bootstrap.exit_code, 0)

        admin_login = self.login(
            self.client,
            "admin@college.edu",
            "AdminSecurePassword123!",
        )
        self.assertEqual(admin_login.status_code, 302)
        review_page = self.client.get("/admin/staff-requests")
        self.assertEqual(review_page.status_code, 200)
        self.assertIn(
            "Faculty Applicant",
            review_page.get_data(as_text=True),
        )
        approval_token = self.csrf_token(review_page)
        self.assertIn("Faculty / Teacher", review_page.get_data(as_text=True))

        with self.app.app_context():
            applicant = User.query.filter_by(email="faculty@college.edu").one()
            approval_request_id = applicant.staff_request.id

        unauthorized_role = self.client.post(
            f"/admin/staff-requests/{approval_request_id}/approve",
            data={
                "csrf_token": approval_token,
                "authorized_role": Role.SUPER_ADMIN.value,
            },
        )
        self.assertEqual(unauthorized_role.status_code, 400)
        with self.app.app_context():
            self.assertEqual(
                db.session.get(StaffRequest, approval_request_id).status,
                RequestStatus.PENDING.value,
            )

        approval = self.client.post(
            f"/admin/staff-requests/{approval_request_id}/approve",
            data={
                "csrf_token": approval_token,
                "authorized_role": Role.HOD.value,
            },
        )
        self.assertEqual(approval.status_code, 302)

        with self.app.app_context():
            applicant = User.query.filter_by(email="faculty@college.edu").one()
            approved_request = db.session.get(StaffRequest, approval_request_id)
            admin = User.query.filter_by(email="admin@college.edu").one()
            self.assertTrue(applicant.is_active)
            self.assertEqual(applicant.status, AccountStatus.ACTIVE.value)
            self.assertEqual(applicant.role, Role.HOD.value)
            self.assertEqual(
                approved_request.status,
                RequestStatus.APPROVED.value,
            )
            self.assertEqual(approved_request.reviewed_by_id, admin.id)
            self.assertIsNotNone(approved_request.reviewed_at)

        approved_client = self.app.test_client()
        approved_login = self.login(
            approved_client,
            "faculty@college.edu",
            "StaffPassword123!",
        )
        self.assertEqual(approved_login.status_code, 302)
        self.assertEqual(
            approved_client.get("/admin/students").status_code,
            200,
        )
        self.assertEqual(approved_client.get("/admin").status_code, 200)
        self.assertEqual(
            approved_client.get("/admin/staff-requests").status_code,
            403,
        )

        rejection_client = self.app.test_client()
        self.submit_staff_request(
            rejection_client,
            email="staff@college.edu",
            employee_id="emp-200",
            requested_role=Role.COLLEGE_STAFF.value,
            password="StaffPassword456!",
        )
        review_page = self.client.get("/admin/staff-requests")
        rejection_token = self.csrf_token(review_page)
        with self.app.app_context():
            rejected_applicant = User.query.filter_by(
                email="staff@college.edu"
            ).one()
            rejection_request_id = rejected_applicant.staff_request.id

        rejection = self.client.post(
            f"/admin/staff-requests/{rejection_request_id}/reject",
            data={"csrf_token": rejection_token},
        )
        self.assertEqual(rejection.status_code, 302)
        with self.app.app_context():
            rejected_applicant = User.query.filter_by(
                email="staff@college.edu"
            ).one()
            rejected_request = db.session.get(StaffRequest, rejection_request_id)
            self.assertFalse(rejected_applicant.is_active)
            self.assertEqual(
                rejected_applicant.status,
                AccountStatus.REJECTED.value,
            )
            self.assertEqual(
                rejected_request.status,
                RequestStatus.REJECTED.value,
            )
            self.assertIsNotNone(rejected_request.reviewed_by_id)
            self.assertIsNotNone(rejected_request.reviewed_at)

        rejected_client = self.app.test_client()
        rejected_login = self.login(
            rejected_client,
            "staff@college.edu",
            "StaffPassword456!",
        )
        self.assertEqual(rejected_login.status_code, 200)
        self.assertEqual(rejected_client.get("/admin").status_code, 302)
        self.assertEqual(rejected_client.get("/admin/students").status_code, 403)
        with rejected_client.session_transaction() as session:
            self.assertNotIn("_user_id", session)

    def test_student_anonymous_and_applicant_cannot_approve_requests(self):
        request_response = self.submit_staff_request(self.client)
        self.assertEqual(request_response.status_code, 302)
        anonymous_response = self.client.get("/admin/staff-requests")
        self.assertEqual(anonymous_response.status_code, 302)
        self.assertIn("/auth/login", anonymous_response.headers["Location"])
        anonymous_dashboard = self.client.get("/admin")
        self.assertEqual(anonymous_dashboard.status_code, 302)
        self.assertIn("/auth/login", anonymous_dashboard.headers["Location"])
        self.assertEqual(self.client.get("/admin/students").status_code, 403)

        student_id = self.create_active_user(
            full_name="Student User",
            email="student@college.edu",
            employee_id="student-001",
            role=Role.STUDENT,
        )
        student_client = self.app.test_client()
        student_login = self.login(
            student_client,
            "student@college.edu",
            "ActiveAccount123!",
        )
        self.assertEqual(student_login.status_code, 302)
        self.assertEqual(
            student_client.get("/admin/staff-requests").status_code,
            403,
        )
        self.assertEqual(student_client.get("/admin").status_code, 403)
        for path in (
            "/admin/students",
            "/admin/students/api/records",
            "/admin/students/1/edit",
            "/admin/students/1/delete",
        ):
            for method in ("GET", "POST", "PUT", "PATCH", "DELETE"):
                with self.subTest(path=path, method=method):
                    response = student_client.open(path, method=method)
                    self.assertEqual(response.status_code, 403)

        student_csrf = self.form_token(student_client, "/auth/login")
        with self.app.app_context():
            request_id = User.query.filter_by(
                email="faculty@college.edu"
            ).one().staff_request.id
        denied_approval = student_client.post(
            f"/admin/staff-requests/{request_id}/approve",
            data={"csrf_token": student_csrf},
        )
        self.assertEqual(denied_approval.status_code, 403)
        with self.app.app_context():
            self.assertEqual(
                db.session.get(User, student_id).role,
                Role.STUDENT.value,
            )
        self_admin_id = self.create_active_user(
            full_name="Main Account Applicant",
            email="self-approver@college.edu",
            employee_id="self-001",
            role=Role.SUPER_ADMIN,
        )
        with self.app.app_context():
            self_admin = db.session.get(User, self_admin_id)
            self_request = StaffRequest(
                applicant=self_admin,
                requested_role=Role.FACULTY.value,
                status=RequestStatus.PENDING.value,
            )
            db.session.add(self_request)
            db.session.commit()
            self_request_id = self_request.id

        self_admin_client = self.app.test_client()
        self.login(
            self_admin_client,
            "self-approver@college.edu",
            "ActiveAccount123!",
        )
        self_admin_csrf = self.csrf_token(
            self_admin_client.get("/admin/staff-requests")
        )
        self_approval = self_admin_client.post(
            f"/admin/staff-requests/{self_request_id}/approve",
            data={
                "csrf_token": self_admin_csrf,
                "authorized_role": Role.FACULTY.value,
            },
        )
        self.assertEqual(self_approval.status_code, 403)
        with self.app.app_context():
            self.assertEqual(
                db.session.get(StaffRequest, self_request_id).status,
                RequestStatus.PENDING.value,
            )

    def test_only_main_account_can_review(self):
        self.submit_staff_request(self.client)
        with self.app.app_context():
            request_id = User.query.filter_by(
                email="faculty@college.edu"
            ).one().staff_request.id

        for role, expected_status in (
            (Role.SUPER_ADMIN, 200),
            (Role.COLLEGE_ADMIN, 403),
            (Role.HOD, 403),
            (Role.FACULTY, 403),
            (Role.COLLEGE_STAFF, 403),
        ):
            with self.subTest(role=role):
                client = self.app.test_client()
                email = f"review-{role.value}@college.edu"
                self.create_active_user(
                    full_name=role.value,
                    email=email,
                    employee_id=f"review-{role.value}-id",
                    role=role,
                )
                self.login(client, email, "ActiveAccount123!")
                response = client.get("/admin/staff-requests")
                self.assertEqual(response.status_code, expected_status)
                if role is Role.COLLEGE_ADMIN:
                    csrf_token = self.form_token(client, "/auth/login")
                    for decision, decision_data in (
                        (
                            "approve",
                            {"authorized_role": Role.FACULTY.value},
                        ),
                        ("reject", {}),
                    ):
                        with self.subTest(decision=decision):
                            denied = client.post(
                                f"/admin/staff-requests/{request_id}/{decision}",
                                data={"csrf_token": csrf_token, **decision_data},
                            )
                            self.assertEqual(denied.status_code, 403)
                            with self.app.app_context():
                                self.assertEqual(
                                    db.session.get(
                                        StaffRequest,
                                        request_id,
                                    ).status,
                                    RequestStatus.PENDING.value,
                                )

    def test_student_management_crud_search_and_duplicate_usn(self):
        self.create_active_user(
            full_name="Faculty Manager",
            email="manager@college.edu",
            employee_id="manager-001",
            role=Role.FACULTY,
        )
        self.login(self.client, "manager@college.edu", "ActiveAccount123!")

        listing = self.client.get("/admin/students")
        self.assertEqual(listing.status_code, 200)
        self.assertIn("No student records yet", listing.get_data(as_text=True))
        token = self.csrf_token(listing)
        created = self.client.post(
            "/admin/students",
            data={
                "csrf_token": token,
                "usn": " abC123 ",
                "full_name": "Asha Student",
                "email": "asha@college.edu",
                "phone_number": "555-0123",
                "department": "Computing",
                "semester": "5",
                "section": "A",
            },
        )
        self.assertEqual(created.status_code, 302)

        with self.app.app_context():
            student = Student.query.one()
            student_id = student.id
            self.assertEqual(student.usn, "ABC123")

        by_usn = self.client.get("/admin/students?q=abc123")
        by_name = self.client.get("/admin/students?q=asha")
        self.assertIn("Asha Student", by_usn.get_data(as_text=True))
        self.assertIn("ABC123", by_name.get_data(as_text=True))
        self.assertIn("asha@college.edu", by_name.get_data(as_text=True))
        self.assertIn("Computing", by_name.get_data(as_text=True))

        duplicate_token = self.csrf_token(self.client.get("/admin/students"))
        duplicate = self.client.post(
            "/admin/students",
            data={
                "csrf_token": duplicate_token,
                "usn": "abc123",
                "full_name": "Duplicate Student",
            },
        )
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn(
            "A student with this USN already exists.",
            duplicate.get_data(as_text=True),
        )

        edit_page = self.client.get(f"/admin/students/{student_id}/edit")
        self.assertEqual(edit_page.status_code, 200)
        edit_token = self.csrf_token(edit_page)
        updated = self.client.post(
            f"/admin/students/{student_id}/edit",
            data={
                "csrf_token": edit_token,
                "usn": "ABC123",
                "full_name": "Asha Updated",
                "email": "asha.updated@college.edu",
                "phone_number": "555-0456",
                "department": "Engineering",
                "semester": "6",
                "section": "B",
            },
        )
        self.assertEqual(updated.status_code, 302)
        with self.app.app_context():
            student = db.session.get(Student, student_id)
            self.assertEqual(student.id, student_id)
            self.assertEqual(student.full_name, "Asha Updated")
            self.assertEqual(student.department, "Engineering")

        add_token = self.csrf_token(self.client.get("/admin/students"))
        second_created = self.client.post(
            "/admin/students",
            data={
                "csrf_token": add_token,
                "usn": "XYZ999",
                "full_name": "Second Student",
            },
        )
        self.assertEqual(second_created.status_code, 302)
        conflict_page = self.client.get(f"/admin/students/{student_id}/edit")
        conflict_edit = self.client.post(
            f"/admin/students/{student_id}/edit",
            data={
                "csrf_token": self.csrf_token(conflict_page),
                "usn": "XYZ999",
                "full_name": "Asha Updated",
            },
        )
        self.assertEqual(conflict_edit.status_code, 400)
        self.assertIn(
            "A student with this USN already exists.",
            conflict_edit.get_data(as_text=True),
        )
        with self.app.app_context():
            unchanged_student = db.session.get(Student, student_id)
            self.assertEqual(unchanged_student.usn, "ABC123")
        delete_page = self.client.get("/admin/students")
        delete_html = delete_page.get_data(as_text=True)
        self.assertIn("return confirm('Delete this student record?');", delete_html)
        delete_token = self.csrf_token(delete_page)
        deleted = self.client.post(
            f"/admin/students/{student_id}/delete",
            data={"csrf_token": delete_token},
        )
        self.assertEqual(deleted.status_code, 302)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Student, student_id))
            remaining = Student.query.one()
            self.assertEqual(remaining.usn, "XYZ999")

    def test_student_management_roles_and_navigation(self):
        self.assertEqual(self.client.get("/admin/students").status_code, 403)
        dashboard_response = self.client.get("/admin")
        self.assertEqual(dashboard_response.status_code, 302)

        for role in (
            Role.SUPER_ADMIN,
            Role.COLLEGE_ADMIN,
            Role.HOD,
            Role.FACULTY,
            Role.COLLEGE_STAFF,
        ):
            with self.subTest(role=role):
                client = self.app.test_client()
                email = f"student-manager-{role.value}@college.edu"
                self.create_active_user(
                    full_name=role.value,
                    email=email,
                    employee_id=f"student-manager-{role.value}",
                    role=role,
                )
                self.login(client, email, "ActiveAccount123!")
                response = client.get("/admin/students")
                self.assertEqual(response.status_code, 200)
                dashboard_html = client.get("/admin").get_data(as_text=True)
                self.assertIn('href="/admin/students"', dashboard_html)
                if role is Role.SUPER_ADMIN:
                    self.assertIn('href="/admin/staff-requests"', dashboard_html)
                else:
                    self.assertNotIn('href="/admin/staff-requests"', dashboard_html)

        student_client = self.app.test_client()
        self.create_active_user(
            full_name="Restricted Student",
            email="restricted-student@college.edu",
            employee_id="restricted-student",
            role=Role.STUDENT,
        )
        self.login(
            student_client,
            "restricted-student@college.edu",
            "ActiveAccount123!",
        )
        self.assertEqual(student_client.get("/admin").status_code, 403)
        for path, method in (
            ("/admin/students", "GET"),
            ("/admin/students", "POST"),
            ("/admin/students/1/edit", "GET"),
            ("/admin/students/1/edit", "POST"),
            ("/admin/students/1/delete", "POST"),
        ):
            with self.subTest(path=path, method=method):
                response = student_client.open(path, method=method)
                self.assertEqual(response.status_code, 403)

    def test_student_management_mutations_require_csrf(self):
        self.create_active_user(
            full_name="CSRF Manager",
            email="csrf-manager@college.edu",
            employee_id="csrf-manager-001",
            role=Role.COLLEGE_STAFF,
        )
        self.login(
            self.client,
            "csrf-manager@college.edu",
            "ActiveAccount123!",
        )
        response = self.client.post(
            "/admin/students",
            data={"usn": "CSRF001", "full_name": "Missing Token"},
        )
        self.assertEqual(response.status_code, 400)
        with self.app.app_context():
            self.assertEqual(Student.query.count(), 0)
