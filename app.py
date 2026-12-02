from pathlib import Path

from flask import Flask, abort, render_template, request
from flask_login import current_user

from admin import (
    STUDENT_MANAGEMENT_URL_PREFIX,
    admin_bp,
    student_management_bp,
)
from attendance import attendance_bp
from auth import auth_bp
from auth.commands import register_auth_commands
from auth.permissions import can_manage_students, can_review_staff_requests
from config import Config
from extensions import csrf, db, login_manager, migrate
from faculty import faculty_bp
from models import User
from student import student_bp


@login_manager.user_loader
def load_user(user_id):
    try:
        user = db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None

    if user is None or not user.is_active or user.status != "active":
        return None
    return user


def _protect_student_management():
    is_student_management_path = (
        request.path == STUDENT_MANAGEMENT_URL_PREFIX
        or request.path.startswith(f"{STUDENT_MANAGEMENT_URL_PREFIX}/")
    )
    if is_student_management_path and not can_manage_students(current_user):
        abort(403)


def create_app(test_config=None):
    """Create and configure the Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    if test_config is not None:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.login_view = app.config.get("LOGIN_VIEW", "auth.login")
    login_manager.session_protection = app.config.get(
        "SESSION_PROTECTION",
        "strong",
    )
    login_manager.init_app(app)
    app.before_request(_protect_student_management)
    csrf.init_app(app)
    register_auth_commands(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(student_management_bp)
    app.register_blueprint(faculty_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(attendance_bp)

    @app.context_processor
    def inject_access_helpers():
        return {
            "can_manage_students": can_manage_students,
            "can_review_staff_requests": can_review_staff_requests,
        }

    if not app.config.get("SECRET_KEY") and not app.testing:
        app.logger.warning(
            "SECRET_KEY is not set. Configure it before enabling sessions or "
            "deploying this application."
        )

    @app.route("/")
    def home():
        return render_template("index.html")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])
