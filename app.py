from functools import wraps
from datetime import datetime

from flask import (
    Flask, flash, redirect, render_template, request, session, url_for
)

from config import Config
from models import (
    db, User, StudentProfile, ExaminerProfile, 
    Course, Examination, Slot, Booking, Rubric
)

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
    if role == "admin": return redirect(url_for("admin_dashboard"))
    elif role == "examiner": return redirect(url_for("examiner_dashboard"))
    elif role == "student": return redirect(url_for("student_dashboard"))
    else:
        session.clear()
        return redirect(url_for("login"))

@app.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    stats = {
        "courses": Course.query.count(),
        "exams": Examination.query.count(),
        "examiners": User.query.filter_by(role="examiner").count(),
        "students": User.query.filter_by(role="student").count(),
        "slots": Slot.query.count(),
        "bookings": Booking.query.count()
    }
    return render_template("admin_dashboard.html", name=session.get("name"), stats=stats)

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

@app.route("/admin/courses")
@role_required("admin")
def admin_courses():
    courses = Course.query.all()
    return render_template("admin_courses.html", courses=courses)

@app.route("/admin/courses/add", methods=["GET", "POST"])
@role_required("admin")
def admin_course_add():
    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "Active")

        if Course.query.filter_by(code=code).first():
            flash("Course code already exists.", "error")
            return render_template("admin_course_edit.html", course=None)

        new_course = Course(code=code, name=name, description=description, status=status)
        db.session.add(new_course)
        db.session.commit()
        flash("Course added successfully.", "success")
        return redirect(url_for("admin_courses"))
    return render_template("admin_course_edit.html", course=None)

@app.route("/admin/courses/edit/<int:id>", methods=["GET", "POST"])
@role_required("admin")
def admin_course_edit(id):
    course = Course.query.get_or_404(id)
    if request.method == "POST":
        course.code = request.form.get("code", "").strip().upper()
        course.name = request.form.get("name", "").strip()
        course.description = request.form.get("description", "").strip()
        course.status = request.form.get("status", "Active")

        db.session.commit()
        flash("Course updated successfully.", "success")
        return redirect(url_for("admin_courses"))
    return render_template("admin_course_edit.html", course=course)

@app.route("/admin/courses/delete/<int:id>", methods=["POST"])
@role_required("admin")
def admin_course_delete(id):
    course = Course.query.get_or_404(id)
    if course.examinations:
        flash("Cannot delete course. It has examinations attached to it.", "error")
        return redirect(url_for("admin_courses"))
    db.session.delete(course)
    db.session.commit()
    flash("Course deleted successfully.", "success")
    return redirect(url_for("admin_courses"))

@app.route("/admin/exams")
@role_required("admin")
def admin_exams():
    exams = Examination.query.all()
    return render_template("admin_exams.html", exams=exams)

@app.route("/admin/exams/add", methods=["GET", "POST"])
@role_required("admin")
def admin_exam_add():
    courses = Course.query.all()
    
    if request.method == "POST":
        def parse_date(date_str):
            return datetime.strptime(date_str, '%Y-%m-%d').date() if date_str else None

        new_exam = Examination(
            course_id=request.form.get("course_id"),
            title=request.form.get("title", "").strip(),
            description=request.form.get("description", "").strip(),
            exam_type=request.form.get("exam_type"),
            duration_minutes=request.form.get("duration_minutes") or None,
            max_marks=request.form.get("max_marks") or None,
            slot_creation_start=parse_date(request.form.get("slot_creation_start")),
            slot_creation_end=parse_date(request.form.get("slot_creation_end")),
            booking_start=parse_date(request.form.get("booking_start")),
            booking_end=parse_date(request.form.get("booking_end")),
            status=request.form.get("status", "Draft")
        )
        
        db.session.add(new_exam)
        db.session.commit()
        flash("Examination created successfully.", "success")
        return redirect(url_for("admin_exams"))

    return render_template("admin_exam_form.html", exam=None, courses=courses)

@app.route("/admin/exams/edit/<int:id>", methods=["GET", "POST"])
@role_required("admin")
def admin_exam_edit(id):
    exam = Examination.query.get_or_404(id)
    courses = Course.query.all()

    if request.method == "POST":
        def parse_date(date_str):
            return datetime.strptime(date_str, '%Y-%m-%d').date() if date_str else None

        exam.course_id = request.form.get("course_id")
        exam.title = request.form.get("title", "").strip()
        exam.description = request.form.get("description", "").strip()
        exam.exam_type = request.form.get("exam_type")
        exam.duration_minutes = request.form.get("duration_minutes") or None
        exam.max_marks = request.form.get("max_marks") or None
        
        exam.slot_creation_start = parse_date(request.form.get("slot_creation_start"))
        exam.slot_creation_end = parse_date(request.form.get("slot_creation_end"))
        exam.booking_start = parse_date(request.form.get("booking_start"))
        exam.booking_end = parse_date(request.form.get("booking_end"))
        
        exam.status = request.form.get("status", "Draft")

        db.session.commit()
        flash("Examination updated successfully.", "success")
        return redirect(url_for("admin_exams"))

    return render_template("admin_exam_form.html", exam=exam, courses=courses)

@app.route("/admin/exams/delete/<int:id>", methods=["POST"])
@role_required("admin")
def admin_exam_delete(id):
    exam = Examination.query.get_or_404(id)
    if exam.slots:
        flash("Cannot delete exam. Slots have already been created for it.", "error")
        return redirect(url_for("admin_exams"))

    db.session.delete(exam)
    db.session.commit()
    flash("Examination deleted successfully.", "success")
    return redirect(url_for("admin_exams"))

@app.route("/admin/exams/<int:exam_id>/rubrics")
@role_required("admin")
def admin_rubrics(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    return render_template("admin_rubrics.html", exam=exam)

@app.route("/admin/exams/<int:exam_id>/rubrics/add", methods=["GET", "POST"])
@role_required("admin")
def admin_rubric_add(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if request.method == "POST":
        criterion = request.form.get("criterion", "").strip()
        description = request.form.get("description", "").strip()
        max_marks = request.form.get("max_marks")
        weightage = request.form.get("weightage", 1.0)
        
        new_rubric = Rubric(
            examination_id=exam.id,
            criterion=criterion,
            description=description,
            max_marks=float(max_marks) if max_marks else 0.0,
            weightage=float(weightage) if weightage else 1.0
        )
        db.session.add(new_rubric)
        db.session.commit()
        flash("Rubric added successfully.", "success")
        return redirect(url_for("admin_rubrics", exam_id=exam.id))
    return render_template("admin_rubric_edit.html", exam=exam, rubric=None)

@app.route("/admin/rubrics/edit/<int:id>", methods=["GET", "POST"])
@role_required("admin")
def admin_rubric_edit(id):
    rubric = Rubric.query.get_or_404(id)
    exam = rubric.examination
    if request.method == "POST":
        rubric.criterion = request.form.get("criterion", "").strip()
        rubric.description = request.form.get("description", "").strip()
        max_marks = request.form.get("max_marks")
        weightage = request.form.get("weightage", 1.0)
        
        rubric.max_marks = float(max_marks) if max_marks else 0.0
        rubric.weightage = float(weightage) if weightage else 1.0
        db.session.commit()
        flash("Rubric updated successfully.", "success")
        return redirect(url_for("admin_rubrics", exam_id=exam.id))
    return render_template("admin_rubric_edit.html", exam=exam, rubric=rubric)

@app.route("/admin/rubrics/delete/<int:id>", methods=["POST"])
@role_required("admin")
def admin_rubric_delete(id):
    rubric = Rubric.query.get_or_404(id)
    exam_id = rubric.examination_id
    db.session.delete(rubric)
    db.session.commit()
    flash("Rubric deleted successfully.", "success")
    return redirect(url_for("admin_rubrics", exam_id=exam_id))

@app.route("/admin/examiners")
@role_required("admin")
def admin_examiners():
    examiners = User.query.filter_by(role="examiner").all()
    return render_template("admin_examiners.html", examiners=examiners)

@app.route("/admin/examiners/approve/<int:id>", methods=["POST"])
@role_required("admin")
def admin_examiner_approve(id):
    user = User.query.get_or_404(id)
    if user.examiner_profile:
        user.examiner_profile.approval_status = "Approved"
        db.session.commit()
        flash(f"Examiner {user.name} approved.", "success")
    return redirect(url_for("admin_examiners"))

@app.route("/admin/examiners/deactivate/<int:id>", methods=["POST"])
@role_required("admin")
def admin_examiner_deactivate(id):
    user = User.query.get_or_404(id)
    if user.examiner_profile:
        user.examiner_profile.approval_status = "Deactivated"
        db.session.commit()
        flash(f"Examiner {user.name} deactivated.", "warning")
    return redirect(url_for("admin_examiners"))

@app.route("/admin/students")
@role_required("admin")
def admin_students():
    query = request.args.get("q", "")
    if query:
        students = User.query.filter_by(role="student").filter(
            User.name.ilike(f"%{query}%") | User.email.ilike(f"%{query}%")
        ).all()
    else:
        students = User.query.filter_by(role="student").all()
    return render_template("admin_students.html", students=students, query=query)

# PHASE 4 & 5: SLOTS, BOOKINGS, OVERRIDES
@app.route("/admin/slots")
@role_required("admin")
def admin_slots():
    slots = Slot.query.all()
    return render_template("admin_slots.html", slots=slots)

@app.route("/admin/bookings")
@role_required("admin")
def admin_bookings():
    query = request.args.get("q", "")
    if query:
        bookings = Booking.query.join(User).filter(
            User.name.ilike(f"%{query}%") | User.email.ilike(f"%{query}%")
        ).all()
    else:
        bookings = Booking.query.all()
    return render_template("admin_bookings.html", bookings=bookings, query=query)

@app.route("/admin/slots/<int:slot_id>/change-examiner", methods=["GET", "POST"])
@role_required("admin")
def admin_change_examiner(slot_id):
    slot = Slot.query.get_or_404(slot_id)
    if request.method == "POST":
        new_examiner_id = request.form.get("examiner_profile_id")
        slot.examiner_profile_id = new_examiner_id
        db.session.commit()
        flash("Examiner changed successfully.", "success")
        return redirect(url_for("admin_slots"))
    
    examiners = ExaminerProfile.query.filter_by(approval_status="Approved").all()
    return render_template("admin_change_examiner.html", slot=slot, examiners=examiners)

@app.route("/admin/bookings/<int:booking_id>/reschedule", methods=["GET", "POST"])
@role_required("admin")
def admin_reschedule(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if request.method == "POST":
        new_slot_id = request.form.get("slot_id")
        new_slot = Slot.query.get(new_slot_id)
        
        if new_slot and new_slot.available_seats > 0:
            old_slot = booking.slot
            old_slot.available_seats += 1
            old_slot.status = "Available"
            
            new_slot.available_seats -= 1
            if new_slot.available_seats == 0:
                new_slot.status = "Full"
                
            booking.slot_id = new_slot_id
            db.session.commit()
            flash("Booking rescheduled successfully.", "success")
            return redirect(url_for("admin_bookings"))
        else:
            flash("Selected slot is full or invalid.", "error")

    available_slots = Slot.query.filter(Slot.available_seats > 0).all()
    return render_template("admin_reschedule.html", booking=booking, slots=available_slots)

if __name__ == "__main__":
    app.run(debug=True)