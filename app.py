from functools import wraps
from datetime import datetime, date

from flask import (
    Flask, flash, redirect, render_template, request, session, url_for
)

from config import Config
from models import (
    db, User, StudentProfile, ExaminerProfile, 
    Course, Examination, Slot, Booking, Rubric, Evaluation, RubricScore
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
            user_id=user.id, student_number=student_number or None,
            department=department or None, year_of_study=int(year_of_study) if year_of_study.isdigit() else None,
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
            user_id=user.id, department=department or None, contact=contact or None, approval_status="Pending",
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
    if "user_id" not in session: return redirect(url_for("login"))
    role = session.get("role")
    if role == "admin": return redirect(url_for("admin_dashboard"))
    elif role == "examiner": return redirect(url_for("examiner_dashboard"))
    elif role == "student": return redirect(url_for("student_dashboard"))
    else:
        session.clear()
        return redirect(url_for("login"))

@app.route("/")
def index():
    return redirect(url_for("dashboard_redirect"))



# ADMIN




@app.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    stats = {
        "courses": Course.query.count(), "exams": Examination.query.count(),
        "examiners": User.query.filter_by(role="examiner").count(), "students": User.query.filter_by(role="student").count(),
        "slots": Slot.query.count(), "bookings": Booking.query.count()
    }
    return render_template("admin_dashboard.html", name=session.get("name"), stats=stats)

@app.route("/admin/courses")
@role_required("admin")
def admin_courses():
    return render_template("admin_courses.html", courses=Course.query.all())

@app.route("/admin/courses/add", methods=["GET", "POST"])
@role_required("admin")
def admin_course_add():
    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        if Course.query.filter_by(code=code).first():
            flash("Course code already exists.", "error")
            return render_template("admin_course_edit.html", course=None)
        db.session.add(Course(code=code, name=request.form.get("name", "").strip(), description=request.form.get("description", "").strip(), status=request.form.get("status", "Active")))
        db.session.commit()
        flash("Course added.", "success")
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
        flash("Course updated.", "success")
        return redirect(url_for("admin_courses"))
    return render_template("admin_course_edit.html", course=course)

@app.route("/admin/courses/delete/<int:id>", methods=["POST"])
@role_required("admin")
def admin_course_delete(id):
    course = Course.query.get_or_404(id)
    if course.examinations: flash("Cannot delete: exams attached.", "error")
    else:
        db.session.delete(course)
        db.session.commit()
        flash("Course deleted.", "success")
    return redirect(url_for("admin_courses"))

@app.route("/admin/exams")
@role_required("admin")
def admin_exams():
    return render_template("admin_exams.html", exams=Examination.query.all())

@app.route("/admin/exams/add", methods=["GET", "POST"])
@role_required("admin")
def admin_exam_add():
    if request.method == "POST":
        def parse_date(d): return datetime.strptime(d, '%Y-%m-%d').date() if d else None
        exam = Examination(
            course_id=request.form.get("course_id"), title=request.form.get("title", "").strip(),
            description=request.form.get("description", "").strip(), exam_type=request.form.get("exam_type"),
            duration_minutes=request.form.get("duration_minutes") or None, max_marks=request.form.get("max_marks") or None,
            slot_creation_start=parse_date(request.form.get("slot_creation_start")), slot_creation_end=parse_date(request.form.get("slot_creation_end")),
            booking_start=parse_date(request.form.get("booking_start")), booking_end=parse_date(request.form.get("booking_end")),
            status=request.form.get("status", "Draft")
        )
        db.session.add(exam)
        db.session.commit()
        flash("Exam created.", "success")
        return redirect(url_for("admin_exams"))
    return render_template("admin_exam_form.html", exam=None, courses=Course.query.all())

@app.route("/admin/exams/edit/<int:id>", methods=["GET", "POST"])
@role_required("admin")
def admin_exam_edit(id):
    exam = Examination.query.get_or_404(id)
    if request.method == "POST":
        def parse_date(d): return datetime.strptime(d, '%Y-%m-%d').date() if d else None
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
        flash("Exam updated.", "success")
        return redirect(url_for("admin_exams"))
    return render_template("admin_exam_form.html", exam=exam, courses=Course.query.all())

@app.route("/admin/exams/delete/<int:id>", methods=["POST"])
@role_required("admin")
def admin_exam_delete(id):
    exam = Examination.query.get_or_404(id)
    if exam.slots: flash("Cannot delete: slots exist.", "error")
    else:
        db.session.delete(exam)
        db.session.commit()
        flash("Exam deleted.", "success")
    return redirect(url_for("admin_exams"))

@app.route("/admin/exams/<int:exam_id>/rubrics")
@role_required("admin")
def admin_rubrics(exam_id):
    return render_template("admin_rubrics.html", exam=Examination.query.get_or_404(exam_id))

@app.route("/admin/exams/<int:exam_id>/rubrics/add", methods=["GET", "POST"])
@role_required("admin")
def admin_rubric_add(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if request.method == "POST":
        db.session.add(Rubric(examination_id=exam.id, criterion=request.form.get("criterion", "").strip(), description=request.form.get("description", "").strip(), max_marks=float(request.form.get("max_marks") or 0), weightage=float(request.form.get("weightage") or 1.0)))
        db.session.commit()
        flash("Rubric added.", "success")
        return redirect(url_for("admin_rubrics", exam_id=exam.id))
    return render_template("admin_rubric_edit.html", exam=exam, rubric=None)

@app.route("/admin/rubrics/edit/<int:id>", methods=["GET", "POST"])
@role_required("admin")
def admin_rubric_edit(id):
    rubric = Rubric.query.get_or_404(id)
    if request.method == "POST":
        rubric.criterion = request.form.get("criterion", "").strip()
        rubric.description = request.form.get("description", "").strip()
        rubric.max_marks = float(request.form.get("max_marks") or 0)
        rubric.weightage = float(request.form.get("weightage") or 1.0)
        db.session.commit()
        flash("Rubric updated.", "success")
        return redirect(url_for("admin_rubrics", exam_id=rubric.examination_id))
    return render_template("admin_rubric_edit.html", exam=rubric.examination, rubric=rubric)

@app.route("/admin/rubrics/delete/<int:id>", methods=["POST"])
@role_required("admin")
def admin_rubric_delete(id):
    rubric = Rubric.query.get_or_404(id)
    exam_id = rubric.examination_id
    db.session.delete(rubric)
    db.session.commit()
    flash("Rubric deleted.", "success")
    return redirect(url_for("admin_rubrics", exam_id=exam_id))

@app.route("/admin/examiners")
@role_required("admin")
def admin_examiners():
    return render_template("admin_examiners.html", examiners=User.query.filter_by(role="examiner").all())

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
    q = request.args.get("q", "")
    students = User.query.filter_by(role="student").filter(User.name.ilike(f"%{q}%") | User.email.ilike(f"%{q}%")).all() if q else User.query.filter_by(role="student").all()
    return render_template("admin_students.html", students=students, query=q)

@app.route("/admin/slots")
@role_required("admin")
def admin_slots():
    return render_template("admin_slots.html", slots=Slot.query.all())

@app.route("/admin/bookings")
@role_required("admin")
def admin_bookings():
    q = request.args.get("q", "")
    bookings = Booking.query.join(User).filter(User.name.ilike(f"%{q}%") | User.email.ilike(f"%{q}%")).all() if q else Booking.query.all()
    return render_template("admin_bookings.html", bookings=bookings, query=q)

@app.route("/admin/slots/<int:slot_id>/change-examiner", methods=["GET", "POST"])
@role_required("admin")
def admin_change_examiner(slot_id):
    slot = Slot.query.get_or_404(slot_id)
    if request.method == "POST":
        slot.examiner_profile_id = request.form.get("examiner_profile_id")
        db.session.commit()
        flash("Examiner changed.", "success")
        return redirect(url_for("admin_slots"))
    return render_template("admin_change_examiner.html", slot=slot, examiners=ExaminerProfile.query.filter_by(approval_status="Approved").all())

@app.route("/admin/bookings/<int:booking_id>/reschedule", methods=["GET", "POST"])
@role_required("admin")
def admin_reschedule(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if request.method == "POST":
        new_slot = Slot.query.get(request.form.get("slot_id"))
        if new_slot and new_slot.available_seats > 0:
            booking.slot.available_seats += 1
            booking.slot.status = "Available"
            new_slot.available_seats -= 1
            if new_slot.available_seats == 0: new_slot.status = "Full"
            booking.slot_id = new_slot.id
            db.session.commit()
            flash("Booking rescheduled.", "success")
            return redirect(url_for("admin_bookings"))
        flash("Slot full or invalid.", "error")
    return render_template("admin_reschedule.html", booking=booking, slots=Slot.query.filter(Slot.available_seats > 0).all())

@app.route("/admin/exams/<int:exam_id>/assign", methods=["GET", "POST"])
@role_required("admin")
def admin_exam_assign(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    all_examiners = ExaminerProfile.query.filter_by(approval_status="Approved").all()
    
    if request.method == "POST":
        exam.examiners = []
        selected_ids = request.form.getlist("examiners")
        for ex_id in selected_ids:
            examiner = ExaminerProfile.query.get(ex_id)
            if examiner:
                exam.examiners.append(examiner)
        db.session.commit()
        flash("Examiners assigned successfully.", "success")
        return redirect(url_for("admin_exams"))

    return render_template("admin_exam_assign.html", exam=exam, all_examiners=all_examiners)

@app.route("/admin/exams/<int:exam_id>/publish", methods=["POST"])
@role_required("admin")
def admin_exam_publish(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    exam.results_published = not exam.results_published
    db.session.commit()
    status = "published" if exam.results_published else "hidden"
    flash(f"Results for {exam.title} are now {status}.", "success")
    return redirect(url_for("admin_exams"))



# EXAMINER ROUTES




@app.route("/examiner/dashboard")
@role_required("examiner")
def examiner_dashboard():
    examiner = User.query.get(session["user_id"]).examiner_profile
    assigned_exams = Examination.query.filter(Examination.examiners.contains(examiner)).all()
    my_slots = Slot.query.filter_by(examiner_profile_id=examiner.id).all()
    my_bookings = Booking.query.filter(Booking.slot_id.in_([s.id for s in my_slots])).all() if my_slots else []
    stats = {
        "exams": len(assigned_exams), "slots": len(my_slots),
        "bookings": len(my_bookings), "pending": len([b for b in my_bookings if not b.evaluation])
    }
    return render_template("examiner_dashboard.html", name=session.get("name"), stats=stats, exams=assigned_exams)

@app.route("/examiner/profile", methods=["GET", "POST"])
@role_required("examiner")
def examiner_profile():
    profile = User.query.get(session["user_id"]).examiner_profile
    if request.method == "POST":
        profile.department = request.form.get("department", "").strip()
        profile.contact = request.form.get("contact", "").strip()
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("examiner_dashboard"))
    return render_template("examiner_profile.html", profile=profile)

@app.route("/examiner/exam/<int:exam_id>/slots")
@role_required("examiner")
def examiner_exam_slots(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    examiner = User.query.get(session["user_id"]).examiner_profile
    if examiner not in exam.examiners:
        flash("Unauthorized.", "error")
        return redirect(url_for("examiner_dashboard"))
    slots = Slot.query.filter_by(examination_id=exam.id, examiner_profile_id=examiner.id).all()
    return render_template("examiner_exam_slots.html", exam=exam, slots=slots, today=date.today())

@app.route("/examiner/slot/add/<int:exam_id>", methods=["GET", "POST"])
@role_required("examiner")
def examiner_slot_add(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    examiner = User.query.get(session["user_id"]).examiner_profile
    today = date.today()
    
    if not (exam.slot_creation_start and exam.slot_creation_end and exam.slot_creation_start <= today <= exam.slot_creation_end):
        flash("Slot creation is closed for this exam.", "error")
        return redirect(url_for("examiner_exam_slots", exam_id=exam.id))

    if request.method == "POST":
        start = datetime.strptime(f"{request.form.get('date')} {request.form.get('start_time')}", '%Y-%m-%d %H:%M')
        end = datetime.strptime(f"{request.form.get('date')} {request.form.get('end_time')}", '%Y-%m-%d %H:%M')
        db.session.add(Slot(
            examination_id=exam.id, examiner_profile_id=examiner.id,
            start_time=start, end_time=end, capacity=int(request.form.get("capacity") or 1)
        ))
        db.session.commit()
        flash("Slot created.", "success")
        return redirect(url_for("examiner_exam_slots", exam_id=exam.id))
    return render_template("examiner_slot_form.html", exam=exam, slot=None)

@app.route("/examiner/slot/edit/<int:slot_id>", methods=["GET", "POST"])
@role_required("examiner")
def examiner_slot_edit(slot_id):
    slot = Slot.query.get_or_404(slot_id)
    examiner = User.query.get(session["user_id"]).examiner_profile
    
    if slot.examiner_profile_id != examiner.id:
        flash("Unauthorized.", "error")
        return redirect(url_for("examiner_dashboard"))

    today = date.today()
    if slot.examination.booking_start and today >= slot.examination.booking_start:
        flash("Cannot edit slots after booking has started.", "error")
        return redirect(url_for("examiner_exam_slots", exam_id=slot.examination_id))

    if request.method == "POST":
        slot.start_time = datetime.strptime(f"{request.form.get('date')} {request.form.get('start_time')}", '%Y-%m-%d %H:%M')
        slot.end_time = datetime.strptime(f"{request.form.get('date')} {request.form.get('end_time')}", '%Y-%m-%d %H:%M')
        slot.capacity = int(request.form.get("capacity") or 1)
        slot.available_seats = slot.capacity - len([b for b in slot.bookings if b.status == "Booked"])
        db.session.commit()
        flash("Slot updated.", "success")
        return redirect(url_for("examiner_exam_slots", exam_id=slot.examination_id))
    return render_template("examiner_slot_form.html", exam=slot.examination, slot=slot)

@app.route("/examiner/slot/delete/<int:slot_id>", methods=["POST"])
@role_required("examiner")
def examiner_slot_delete(slot_id):
    slot = Slot.query.get_or_404(slot_id)
    examiner = User.query.get(session["user_id"]).examiner_profile
    if slot.examiner_profile_id != examiner.id:
        flash("Unauthorized.", "error")
        return redirect(url_for("examiner_dashboard"))

    if slot.examination.booking_start and date.today() >= slot.examination.booking_start:
        flash("Cannot delete slots after booking has started.", "error")
    elif slot.bookings:
        flash("Cannot delete slot with active bookings.", "error")
    else:
        db.session.delete(slot)
        db.session.commit()
        flash("Slot deleted.", "success")
    return redirect(url_for("examiner_exam_slots", exam_id=slot.examination_id))

@app.route("/examiner/slot/<int:slot_id>/students")
@role_required("examiner")
def examiner_slot_students(slot_id):
    slot = Slot.query.get_or_404(slot_id)
    examiner = User.query.get(session["user_id"]).examiner_profile
    if slot.examiner_profile_id != examiner.id:
        flash("Unauthorized.", "error")
        return redirect(url_for("examiner_dashboard"))
    return render_template("examiner_slot_students.html", slot=slot)

@app.route("/examiner/evaluate/<int:booking_id>", methods=["GET", "POST"])
@role_required("examiner")
def examiner_evaluate(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    examiner = User.query.get(session["user_id"]).examiner_profile
    
    if booking.slot.examiner_profile_id != examiner.id:
        flash("Unauthorized.", "error")
        return redirect(url_for("examiner_dashboard"))
        
    if request.method == "POST":
        evaluation = Evaluation(
            booking_id=booking.id,
            total_marks=0,
            remarks=request.form.get("overall_remarks", "").strip()
        )
        db.session.add(evaluation)
        db.session.flush()

        total = 0
        for rubric in booking.slot.examination.rubrics:
            marks = float(request.form.get(f"rubric_{rubric.id}") or 0)
            total += marks
            db.session.add(RubricScore(
                evaluation_id=evaluation.id, rubric_id=rubric.id, marks_awarded=marks
            ))
        
        evaluation.total_marks = total
        booking.status = "Completed"
        db.session.commit()
        flash("Evaluation submitted.", "success")
        return redirect(url_for("examiner_slot_students", slot_id=booking.slot_id))

    return render_template("examiner_evaluate.html", booking=booking)




# STUDENT ROUTES 





@app.route("/student/dashboard")
@role_required("student")
def student_dashboard():
    user = User.query.get(session["user_id"])
    my_bookings = Booking.query.filter_by(student_id=user.id).all()
    upcoming = [b for b in my_bookings if b.status == 'Booked']
    stats = {
        "total_bookings": len(my_bookings),
        "upcoming": len(upcoming)
    }
    return render_template("student_dashboard.html", name=session.get("name"), stats=stats, upcoming=upcoming)

@app.route("/student/profile", methods=["GET", "POST"])
@role_required("student")
def student_profile():
    user = User.query.get(session["user_id"])
    profile = user.student_profile
    if request.method == "POST":
        profile.department = request.form.get("department", "").strip()
        year = request.form.get("year_of_study", "").strip()
        profile.year_of_study = int(year) if year.isdigit() else None
        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("student_dashboard"))
    return render_template("student_profile.html", profile=profile)

@app.route("/student/exams")
@role_required("student")
def student_exams():
    query = request.args.get("q", "")
    exams = Examination.query.filter(Examination.status.in_(["Booking Open", "Closed"]))
    if query:
        exams = exams.filter(Examination.title.ilike(f"%{query}%"))
    exams = exams.all()
    return render_template("student_exams.html", exams=exams, query=query)

@app.route("/student/exam/<int:exam_id>/slots")
@role_required("student")
def student_exam_slots(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    user = User.query.get(session["user_id"])
    
    existing_booking = Booking.query.join(Slot).filter(
        Booking.student_id == user.id,
        Slot.examination_id == exam.id,
        Booking.status == "Booked"
    ).first()
    
    slots = Slot.query.filter_by(examination_id=exam.id, status="Available").filter(Slot.available_seats > 0).all()
    return render_template("student_exam_slots.html", exam=exam, slots=slots, existing_booking=existing_booking, today=date.today())

@app.route("/student/book/<int:slot_id>", methods=["POST"])
@role_required("student")
def student_book_slot(slot_id):
    slot = Slot.query.get_or_404(slot_id)
    exam = slot.examination
    user = User.query.get(session["user_id"])
    today = date.today()

    if not (exam.booking_start and exam.booking_end and exam.booking_start <= today <= exam.booking_end):
        flash("Booking is not currently open for this exam.", "error")
        return redirect(url_for("student_exam_slots", exam_id=exam.id))

    if slot.available_seats <= 0:
        flash("This slot is already full.", "error")
        return redirect(url_for("student_exam_slots", exam_id=exam.id))

    existing = Booking.query.join(Slot).filter(
        Booking.student_id == user.id,
        Slot.examination_id == exam.id,
        Booking.status == "Booked"
    ).first()
    if existing:
        flash("You have already booked a slot for this exam.", "error")
        return redirect(url_for("student_exam_slots", exam_id=exam.id))

    new_booking = Booking(student_id=user.id, slot_id=slot.id, status="Booked")
    slot.available_seats -= 1
    if slot.available_seats == 0:
        slot.status = "Full"
        
    db.session.add(new_booking)
    db.session.commit()
    flash("Slot booked successfully!", "success")
    return redirect(url_for("student_dashboard"))

@app.route("/student/cancel/<int:booking_id>", methods=["POST"])
@role_required("student")
def student_cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    user = User.query.get(session["user_id"])
    
    if booking.student_id != user.id:
        flash("Unauthorized.", "error")
        return redirect(url_for("student_dashboard"))
        
    exam = booking.slot.examination
    today = date.today()

    if not exam.booking_end or today > exam.booking_end:
        flash("Cannot cancel. The booking deadline has passed.", "error")
        return redirect(url_for("student_dashboard"))

    booking.status = "Cancelled"
    booking.slot.available_seats += 1
    booking.slot.status = "Available"
    
    db.session.commit()
    flash("Booking cancelled successfully.", "success")
    return redirect(url_for("student_dashboard"))

@app.route("/student/bookings")
@role_required("student")
def student_bookings():
    user = User.query.get(session["user_id"])
    my_bookings = Booking.query.filter_by(student_id=user.id).order_by(Booking.booked_at.desc()).all()
    return render_template("student_bookings.html", bookings=my_bookings)


if __name__ == "__main__":
    app.run(debug=True)