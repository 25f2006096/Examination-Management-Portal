from functools import wraps

from flask import (
    Flask, flash, redirect, render_template, request, session, url_for
)

from config import Config
from models import db, User, StudentProfile, ExaminerProfile

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

with app.app_context():
    db.create_all()


def role_required(role):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in first.", "error")
                return redirect(url_for("login"))
            if session.get("role") != role:
                flash("You are not authorized to access that page.", "error")
                return redirect(url_for("login"))
            return view_func(*args, **kwargs)
        return wrapper
    return decorator


@app.route("/register/student", methods=["GET", "POST"])
def register_student():
    if "user_id" in session:
        return redirect(url_for("dashboard_redirect"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        student_number = request.form.get("student_number", "").strip()
        department = request.form.get("department", "").strip()
        year_of_study = request.form.get("year_of_study", "").strip()

        if not name or not email or not password:
            flash("Name, email and password are required.", "error")
            return render_template("register_student.html")

        if password != confirm:
            flash("Passwords do not match.", "error")
            return render_template("register_student.html")

        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "error")
            return render_template("register_student.html")

        if student_number and StudentProfile.query.filter_by(student_number=student_number).first():
            flash("Student number already registered.", "error")
            return render_template("register_student.html")

        user = User(name=name, email=email, role="student")
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        profile = StudentProfile(
            user_id=user.id,
            student_number=student_number or None,
            department=department or None,
            year_of_study=int(year_of_study) if year_of_study.isdigit() else None,
        )
        db.session.add(profile)
        db.session.commit()

        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register_student.html")


@app.route("/register/examiner", methods=["GET", "POST"])
def register_examiner():
    if "user_id" in session:
        return redirect(url_for("dashboard_redirect"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        department = request.form.get("department", "").strip()
        contact = request.form.get("contact", "").strip()

        if not name or not email or not password:
            flash("Name, email and password are required.", "error")
            return render_template("register_examiner.html")

        if password != confirm:
            flash("Passwords do not match.", "error")
            return render_template("register_examiner.html")

        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "error")
            return render_template("register_examiner.html")

        user = User(name=name, email=email, role="examiner")
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        profile = ExaminerProfile(
            user_id=user.id,
            department=department or None,
            contact=contact or None,
            approval_status="Pending",
        )
        db.session.add(profile)
        db.session.commit()

        flash("Registration successful. Wait for Admin approval before logging in.", "success")
        return redirect(url_for("login"))

    return render_template("register_examiner.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard_redirect"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Email and password are required.", "error")
            return render_template("login.html")

        user = User.query.filter_by(email=email).first()

        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "error")
            return render_template("login.html")

        if user.role == "examiner":
            profile = user.examiner_profile
            if profile is None or profile.approval_status != "Approved":
                status = profile.approval_status if profile else "Pending"
                flash(f"Examiner account not approved yet (status: {status}).", "error")
                return render_template("login.html")

        session["user_id"] = user.id
        session["role"] = user.role
        session["name"] = user.name

        return redirect(url_for("dashboard_redirect"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("login"))



@app.route("/dashboard")
def dashboard_redirect():
    if "user_id" not in session:
        return redirect(url_for("login"))

    role = session.get("role")
    if role == "admin":
        return redirect(url_for("admin_dashboard"))
    elif role == "examiner":
        return redirect(url_for("examiner_dashboard"))
    elif role == "student":
        return redirect(url_for("student_dashboard"))
    else:
        session.clear()
        return redirect(url_for("login"))



@app.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    return render_template("admin_dashboard.html", name=session.get("name"))


@app.route("/examiner/dashboard")
@role_required("examiner")
def examiner_dashboard():
    return render_template("examiner_dashboard.html", name=session.get("name"))


@app.route("/student/dashboard")
@role_required("student")
def student_dashboard():
    return render_template("student_dashboard.html", name=session.get("name"))


@app.route("/")
def index():
    return redirect(url_for("dashboard_redirect"))


if __name__ == "__main__":
    app.run(debug=True)