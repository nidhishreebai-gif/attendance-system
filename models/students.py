from sqlalchemy import Index, func

from extensions import db


class Student(db.Model):
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    usn = db.Column(db.String(32), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254))
    phone_number = db.Column(db.String(32))
    department = db.Column(db.String(120))
    semester = db.Column(db.String(20))
    section = db.Column(db.String(20))

    __table_args__ = (
        Index("uq_students_usn_lower", func.lower(usn), unique=True),
    )
