import os
from pathlib import Path


def _database_uri():
    database_url = os.environ.get("DATABASE_URL")
    if database_url:
        if database_url.startswith("postgres://"):
            return database_url.replace(
                "postgres://", "postgresql+psycopg://", 1
            )
        if database_url.startswith("postgresql://"):
            return database_url.replace(
                "postgresql://", "postgresql+psycopg://", 1
            )
        return database_url

    database_path = Path(__file__).resolve().parent / "instance" / "attendance.db"
    return f"sqlite:///{database_path.as_posix()}"


def _environment_flag(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    LOGIN_VIEW = "auth.login"
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    DEBUG = _environment_flag("FLASK_DEBUG")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _environment_flag("SESSION_COOKIE_SECURE")
    SESSION_PROTECTION = "strong"

    WTF_CSRF_ENABLED = True
