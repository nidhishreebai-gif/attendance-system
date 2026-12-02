"""Add student records

Revision ID: 2d41d1f6b8c2
Revises: 855809a136a9
Create Date: 2026-12-02

"""
from alembic import op
import sqlalchemy as sa


revision = "2d41d1f6b8c2"
down_revision = "855809a136a9"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("usn", sa.String(length=32), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("department", sa.String(length=120), nullable=True),
        sa.Column("semester", sa.String(length=20), nullable=True),
        sa.Column("section", sa.String(length=20), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_students_usn_lower",
        "students",
        [sa.text("lower(usn)")],
        unique=True,
    )


def downgrade():
    op.drop_index("uq_students_usn_lower", table_name="students")
    op.drop_table("students")
