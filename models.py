from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # admin / examiner / student

    examiner_profile = db.relationship(
        "ExaminerProfile", back_populates="user", uselist=False
    )
    student_profile = db.relationship(
        "StudentProfile", back_populates="user", uselist=False
    )
    bookings = db.relationship("Booking", back_populates="student")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class ExaminerProfile(db.Model):
    __tablename__ = "examiner_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False
    )
    department = db.Column(db.String(100))
    contact = db.Column(db.String(120))
    approval_status = db.Column(db.String(20), default="Pending")  # Pending / Approved / Deactivated

    user = db.relationship("User", back_populates="examiner_profile")
    slots = db.relationship("Slot", back_populates="examiner")


class StudentProfile(db.Model):
    __tablename__ = "student_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False
    )
    student_number = db.Column(db.String(30), unique=True)
    department = db.Column(db.String(100))
    year_of_study = db.Column(db.Integer)

    user = db.relationship("User", back_populates="student_profile")


class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default="Active")  # Active / Inactive

    examinations = db.relationship("Examination", back_populates="course")


class Examination(db.Model):
    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id"), nullable=False
    )
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    exam_type = db.Column(db.String(30))  # Viva / Practical / Project Demo / Assessment
    duration_minutes = db.Column(db.Integer)
    max_marks = db.Column(db.Integer)
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
    slot_creation_start = db.Column(db.Date)
    slot_creation_end = db.Column(db.Date)
    booking_start = db.Column(db.Date)
    booking_end = db.Column(db.Date)
    # Draft / Slot Creation / Booking Open / Closed / Completed
    status = db.Column(db.String(30), default="Draft")
    results_published = db.Column(db.Boolean, default=False)

    course = db.relationship("Course", back_populates="examinations")
    rubrics = db.relationship("Rubric", back_populates="examination")
    slots = db.relationship("Slot", back_populates="examination")
    examiners = db.relationship("ExaminerProfile", secondary="exam_examiners")


class ExamExaminer(db.Model):
    __tablename__ = "exam_examiners"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id"), nullable=False
    )
    examiner_profile_id = db.Column(
        db.Integer, db.ForeignKey("examiner_profiles.id"), nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            "examination_id", "examiner_profile_id",
            name="unique_exam_examiner"
        ),
    )


class Rubric(db.Model):
    __tablename__ = "rubrics"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id"), nullable=False
    )
    criterion = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    max_marks = db.Column(db.Float, nullable=False)
    weightage = db.Column(db.Float, default=1.0)

    examination = db.relationship("Examination", back_populates="rubrics")
    rubric_scores = db.relationship("RubricScore", back_populates="rubric")


class Slot(db.Model):
    __tablename__ = "slots"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id"), nullable=False
    )
    examiner_profile_id = db.Column(
        db.Integer, db.ForeignKey("examiner_profiles.id"), nullable=False
    )
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    capacity = db.Column(db.Integer, default=1, nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default="Available")  # Available / Full / Cancelled / Completed

    examination = db.relationship("Examination", back_populates="slots")
    examiner = db.relationship("ExaminerProfile", back_populates="slots")
    bookings = db.relationship("Booking", back_populates="slot")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        if self.available_seats is None:
            self.available_seats = self.capacity if self.capacity is not None else 1


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False
    )
    slot_id = db.Column(
        db.Integer, db.ForeignKey("slots.id"), nullable=False
    )
    booked_at = db.Column(db.DateTime, default=datetime.now)
    status = db.Column(db.String(30), default="Booked")  # Booked / Cancelled / Completed

    student = db.relationship("User", back_populates="bookings")
    slot = db.relationship("Slot", back_populates="bookings")
    evaluation = db.relationship(
        "Evaluation", back_populates="booking", uselist=False
    )


class Evaluation(db.Model):
    __tablename__ = "evaluations"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(
        db.Integer, db.ForeignKey("bookings.id"), unique=True, nullable=False
    )
    total_marks = db.Column(db.Float, default=0)
    remarks = db.Column(db.Text)
    evaluated_at = db.Column(db.DateTime, default=datetime.now)

    booking = db.relationship("Booking", back_populates="evaluation")
    rubric_scores = db.relationship(
        "RubricScore", back_populates="evaluation"
    )


class RubricScore(db.Model):
    __tablename__ = "rubric_scores"

    id = db.Column(db.Integer, primary_key=True)
    evaluation_id = db.Column(
        db.Integer, db.ForeignKey("evaluations.id"), nullable=False
    )
    rubric_id = db.Column(
        db.Integer, db.ForeignKey("rubrics.id"), nullable=False
    )
    marks_awarded = db.Column(db.Float, nullable=False)
    remarks = db.Column(db.Text)

    evaluation = db.relationship("Evaluation", back_populates="rubric_scores")
    rubric = db.relationship("Rubric", back_populates="rubric_scores")
